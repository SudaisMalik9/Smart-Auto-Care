import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smart_auto_care_new/screens/branch_applications_screen.dart';
import 'package:smart_auto_care_new/screens/branch_manager_dashboard.dart';
import 'package:smart_auto_care_new/screens/branch_manager_invitations_screen.dart';
import 'package:smart_auto_care_new/screens/invoices_screen.dart';

void main() {
  testWidgets(
    'BranchApplicationsScreen displays applications and opens submission dialog',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchApplicationsScreen(
            workshopId: 1,
            workshopName: 'AutoCare Premium Workshop',
            initialApplications: [
              {
                'id': 10,
                'name': 'F-10 Markaz Branch',
                'city': 'Islamabad',
                'address': 'Plot 12, F-10 Markaz',
                'status': 'PENDING',
                'admin_note': '',
              },
              {
                'id': 11,
                'name': 'Chaklala Branch',
                'city': 'Rawalpindi',
                'address': 'Scheme 3',
                'status': 'APPROVED',
                'admin_note': 'Verified documents.',
              },
            ],
          ),
        ),
      );

      expect(find.text('F-10 Markaz Branch'), findsOneWidget);
      expect(find.text('PENDING'), findsOneWidget);
      expect(find.text('Chaklala Branch'), findsOneWidget);
      expect(find.text('APPROVED'), findsOneWidget);

      await tester.tap(find.text('Apply New Branch'));
      await tester.pumpAndSettle();

      expect(find.text('New Branch Application'), findsOneWidget);
      expect(find.text('Attach Verification PDF / Image'), findsOneWidget);
    },
  );

  testWidgets(
    'BranchManagerInvitationsScreen invites a manager and revokes pending invites',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchManagerInvitationsScreen(
            branchId: 2,
            branchName: 'Saddar Main Branch',
            initialInvitations: [
              {'id': 20, 'email': 'existing@demo.com', 'status': 'PENDING'},
            ],
          ),
        ),
      );

      expect(find.text('existing@demo.com'), findsOneWidget);
      expect(find.text('Revoke'), findsOneWidget);

      await tester.tap(find.text('Revoke'));
      await tester.pumpAndSettle();
      expect(find.text('REVOKED'), findsOneWidget);

      await tester.tap(find.text('Invite Manager'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextFormField), 'newmgr@demo.com');
      await tester.tap(find.widgetWithText(ElevatedButton, 'Send Invite'));
      await tester.pumpAndSettle();

      expect(find.text('newmgr@demo.com'), findsOneWidget);
    },
  );

  testWidgets(
    'InvoicesScreen manager mode shows Create Invoice and records cash payment',
    (WidgetTester tester) async {
      final invoices = [
        {
          'id': 50,
          'invoice_number': 'INV-20261227-001',
          'branch_name': 'Saddar Main Branch',
          'status': 'UNPAID',
          'subtotal': '4000.00',
          'discount': '0.00',
          'tax': '0.00',
          'total_amount': '4000.00',
          'amount_paid': '0.00',
          'balance_due': '4000.00',
          'items': [],
        },
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: InvoicesScreen(
            branchId: 2,
            canManage: true,
            initialInvoices: invoices,
          ),
        ),
      );

      expect(find.text('Create Invoice'), findsOneWidget);

      await tester.tap(find.text('INV-20261227-001'));
      await tester.pumpAndSettle();

      expect(find.text('Record Cash Payment'), findsOneWidget);
      expect(find.text('Upload Bill Photo'), findsOneWidget);

      await tester.tap(find.text('Record Cash Payment'));
      await tester.pumpAndSettle();

      await tester.tap(find.widgetWithText(ElevatedButton, 'Record Payment'));
      await tester.pumpAndSettle();

      expect(find.text('Paid'), findsWidgets);
    },
  );

  testWidgets(
    'BranchManagerDashboard exposes Roadside Assistance and Branch Invoices',
    (WidgetTester tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: BranchManagerDashboard(
            initialProfile: {
              'role': 'BRANCH_MANAGER',
              'is_approved': true,
              'approval_status': 'APPROVED',
              'branch_id': 5,
            },
            initialBranch: {
              'id': 5,
              'name': 'Blue Area Service Center',
              'workshop_name': 'AutoCare Premium Workshop',
              'city': 'Islamabad',
              'address': 'Jinnah Avenue',
            },
          ),
        ),
      );

      await tester.scrollUntilVisible(find.text('Roadside Assistance'), 200);
      expect(find.text('Roadside Assistance'), findsOneWidget);
      expect(find.text('Branch Invoices'), findsOneWidget);
    },
  );
}
