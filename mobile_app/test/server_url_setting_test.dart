import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/main.dart';
import 'package:smart_auto_care_new/screens/login_screen.dart';
import 'package:smart_auto_care_new/services/api_config.dart';

void main() {
  setUp(() {
    FlutterSecureStorage.setMockInitialValues({});
  });

  tearDown(() async {
    await ApiConfig.resetBaseUrl();
  });

  group('ApiConfig URL normalization & runtime override', () {
    test('normalizes bare tunnel URL and /api URL identically', () {
      expect(
        ApiConfig.normalizeBaseUrl('https://abc-123.trycloudflare.com'),
        'https://abc-123.trycloudflare.com/api/',
      );
      expect(
        ApiConfig.normalizeBaseUrl('  https://abc-123.trycloudflare.com///  '),
        'https://abc-123.trycloudflare.com/api/',
      );
      expect(
        ApiConfig.normalizeBaseUrl('https://abc-123.trycloudflare.com/api'),
        'https://abc-123.trycloudflare.com/api/',
      );
      expect(
        ApiConfig.normalizeBaseUrl('http://192.168.1.50:8000/api/'),
        'http://192.168.1.50:8000/api/',
      );
    });

    test('rejects empty or non-http/https URLs', () {
      expect(
        () => ApiConfig.normalizeBaseUrl('   '),
        throwsA(isA<FormatException>()),
      );
      expect(
        () => ApiConfig.normalizeBaseUrl('ftp://example.com'),
        throwsA(isA<FormatException>()),
      );
      expect(
        () => ApiConfig.normalizeBaseUrl('example.com'),
        throwsA(isA<FormatException>()),
      );
    });

    test(
      'setBaseUrl updates all endpoint getters and resetBaseUrl restores',
      () async {
        await ApiConfig.setBaseUrl('https://tunnel-demo.trycloudflare.com');

        expect(ApiConfig.isCustomBaseUrl, isTrue);
        expect(ApiConfig.baseUrl, 'https://tunnel-demo.trycloudflare.com/api/');
        expect(
          ApiConfig.login,
          'https://tunnel-demo.trycloudflare.com/api/auth/login/',
        );
        expect(
          ApiConfig.customerReminders,
          'https://tunnel-demo.trycloudflare.com/api/customers/reminders/',
        );

        await ApiConfig.resetBaseUrl();

        expect(ApiConfig.isCustomBaseUrl, isFalse);
        expect(ApiConfig.baseUrl, ApiConfig.defaultBaseUrl);
      },
    );

    test('parses live discovery Gist and raw JSON payloads safely', () {
      const gistPayload =
          '{"files":{"smart_auto_care_live_server.json":{"content":"{\\"api_url\\":\\"https://demo-live.trycloudflare.com\\"}"}}}';
      expect(
        ApiConfig.parseDiscoveredApiUrl(gistPayload),
        'https://demo-live.trycloudflare.com/api/',
      );

      const lhrPayload = '{"api_url":"https://abc123.app.lhr.life/api/"}';
      expect(
        ApiConfig.parseDiscoveredApiUrl(lhrPayload),
        'https://abc123.app.lhr.life/api/',
      );

      const localhostPlaceholder = '{"api_url":"http://127.0.0.1:8000/api/"}';
      expect(ApiConfig.parseDiscoveredApiUrl(localhostPlaceholder), isNull);

      expect(
        ApiConfig.isEphemeralTunnelUrl(
          'https://old-link.trycloudflare.com/api/',
        ),
        isTrue,
      );
      expect(
        ApiConfig.isEphemeralTunnelUrl('https://abc.app.lhr.life/api/'),
        isTrue,
      );
      expect(
        ApiConfig.isEphemeralTunnelUrl('https://api.smartautocare.pk/api/'),
        isFalse,
      );
    });
  });

  testWidgets(
    'Server URL dialog opens from WelcomeScreen, validates, and saves',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1280, 900);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(const SmartAutoCareApp());

      final settingsButton = find.byTooltip('Server URL');
      expect(settingsButton, findsOneWidget);

      await tester.tap(settingsButton);
      await tester.pumpAndSettle();

      expect(find.text('Server URL'), findsOneWidget);
      expect(find.text('Test Connection'), findsOneWidget);
      expect(find.text('Reset Default'), findsOneWidget);

      // Invalid URL shows inline validation error
      await tester.enterText(find.byType(TextField), 'not-a-valid-url');
      await tester.tap(find.widgetWithText(ElevatedButton, 'Save'));
      await tester.pumpAndSettle();

      expect(
        find.text('Server URL must start with http:// or https://.'),
        findsOneWidget,
      );

      // Valid tunnel URL saves & normalizes
      await tester.enterText(
        find.byType(TextField),
        'https://live-test.trycloudflare.com',
      );
      await tester.tap(find.widgetWithText(ElevatedButton, 'Save'));
      await tester.pumpAndSettle();

      expect(ApiConfig.baseUrl, 'https://live-test.trycloudflare.com/api/');
    },
  );

  testWidgets(
    'Server URL dialog opens from LoginScreen and resets to default',
    (WidgetTester tester) async {
      await ApiConfig.setBaseUrl('https://custom.trycloudflare.com');

      await tester.pumpWidget(const MaterialApp(home: LoginScreen()));

      await tester.tap(find.byTooltip('Server URL'));
      await tester.pumpAndSettle();

      expect(find.text('Server URL'), findsOneWidget);

      await tester.tap(find.widgetWithText(TextButton, 'Reset Default'));
      await tester.pumpAndSettle();

      expect(ApiConfig.baseUrl, ApiConfig.defaultBaseUrl);
    },
  );
}
