import 'package:flutter_test/flutter_test.dart';
import 'package:smart_auto_care_new/services/api_config.dart';
import 'package:smart_auto_care_new/services/api_service.dart';

void main() {
  group('ApiConfig endpoints', () {
    test('all endpoints share baseUrl prefix and trailing slash', () {
      const endpoints = [
        ApiConfig.register,
        ApiConfig.login,
        ApiConfig.logout,
        ApiConfig.profile,
        ApiConfig.customerProfile,
        ApiConfig.customerVehicles,
        ApiConfig.chatConversations,
        ApiConfig.publicWorkshops,
        ApiConfig.customerWorkshopBranches,
        ApiConfig.appointments,
        ApiConfig.repairs,
        ApiConfig.billingInvoices,
        ApiConfig.assistance,
        ApiConfig.notifications,
      ];

      for (final endpoint in endpoints) {
        expect(endpoint.startsWith(ApiConfig.baseUrl), isTrue);
        expect(endpoint.endsWith('/'), isTrue);
      }
    });

    test('workshop discovery points to official public branches route', () {
      expect(
        ApiConfig.customerWorkshopBranches,
        '${ApiConfig.baseUrl}workshops/public/branches/',
      );
      expect(
        ApiConfig.publicWorkshops,
        '${ApiConfig.baseUrl}workshops/public/',
      );
    });

    test(
      'billing, assistance, and notifications routes match API contract',
      () {
        expect(
          ApiConfig.billingInvoices,
          '${ApiConfig.baseUrl}billing/invoices/',
        );
        expect(ApiConfig.assistance, '${ApiConfig.baseUrl}assistance/');
        expect(ApiConfig.notifications, '${ApiConfig.baseUrl}notifications/');
      },
    );
  });

  group('ApiService token state', () {
    tearDown(() {
      ApiService.authToken = null;
    });

    test('authToken can be assigned and cleared', () {
      expect(ApiService.authToken, isNull);
      ApiService.authToken = 'sample-token-123';
      expect(ApiService.authToken, 'sample-token-123');
      ApiService.authToken = null;
      expect(ApiService.authToken, isNull);
    });
  });
}
