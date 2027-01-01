import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/forgot_password_screen.dart';
import 'package:smart_auto_care_new/screens/vehicle_service_records_screen.dart';
import 'package:smart_auto_care_new/screens/workshop_reviews_screen.dart';

void main() {
  group('ForgotPasswordScreen 3-step OTP UI', () {
    testWidgets('renders step 1 email validation cleanly', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(const MaterialApp(home: ForgotPasswordScreen()));

      expect(find.text('1. Email'), findsOneWidget);
      expect(find.text('2. Verify OTP'), findsOneWidget);
      expect(find.text('3. New Password'), findsOneWidget);

      await tester.tap(find.text('Send Verification Code'));
      await tester.pumpAndSettle();

      expect(find.text('Please enter your email address.'), findsOneWidget);
    });

    testWidgets('renders step 2 6-digit OTP validation cleanly', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: ForgotPasswordScreen(
            initialEmail: 'driver@example.com',
            initialStep: 1,
          ),
        ),
      );

      expect(find.text('Verify Code'), findsOneWidget);
      await tester.tap(find.text('Verify Code'));
      await tester.pumpAndSettle();

      expect(find.text('Enter the 6-digit verification code.'), findsOneWidget);
    });

    testWidgets('renders step 3 password validation cleanly', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: ForgotPasswordScreen(
            initialEmail: 'driver@example.com',
            initialStep: 2,
          ),
        ),
      );

      expect(find.text('Reset Password'), findsOneWidget);
      await tester.tap(find.text('Reset Password'));
      await tester.pumpAndSettle();

      expect(
        find.text('Password must be at least 8 characters.'),
        findsOneWidget,
      );
    });
  });

  testWidgets(
    'VehicleServiceRecordsScreen displays oil-change records and logs new record',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: VehicleServiceRecordsScreen(
            vehicleId: 10,
            vehicleLabel: 'Toyota Corolla',
            initialRecords: [
              {
                'id': 1,
                'service_type': 'OIL_CHANGE',
                'service_date': '2027-01-01',
                'service_mileage_km': 45000,
                'next_service_mileage_km': 50000,
                'oil_type': '5W-30 Full Synthetic',
              },
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('OIL CHANGE'), findsOneWidget);
      expect(find.text('Service Mileage: 45000 km'), findsOneWidget);
      expect(find.text('Oil Type: 5W-30 Full Synthetic'), findsOneWidget);

      await tester.tap(find.text('Log Service Record'));
      await tester.pumpAndSettle();

      expect(find.text('Log Oil Change / Service'), findsOneWidget);
      expect(find.textContaining('Odometer'), findsNothing);
    },
  );

  testWidgets(
    'WorkshopReviewsScreen displays average rating, reviews, and Edit/Delete for own review',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: WorkshopReviewsScreen(
            workshopId: 1,
            workshopName: 'Apex Motors',
            currentCustomerId: 3,
            canLeaveReview: true,
            initialSummary: {
              'workshop_id': 1,
              'workshop_name': 'Apex Motors',
              'average_rating': 4.8,
              'review_count': 2,
              'reviews': [
                {
                  'id': 10,
                  'customer': 3,
                  'customer_name': 'Ayesha Khan',
                  'branch_name': 'Saddar Branch',
                  'rating': 5,
                  'comment': 'Honest estimate and fast brake job.',
                },
              ],
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('4.8 / 5.0'), findsOneWidget);
      expect(find.text('2 review(s)'), findsOneWidget);
      expect(find.text('Ayesha Khan'), findsOneWidget);
      expect(find.text('Honest estimate and fast brake job.'), findsOneWidget);
      expect(find.text('Edit'), findsOneWidget);
      expect(find.text('Delete'), findsOneWidget);
      expect(find.text('Leave a Review'), findsOneWidget);
    },
  );
}
