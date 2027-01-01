import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/auth_service.dart';
import '../services/branch_manager_service.dart';
import '../services/repair_service.dart';
import 'branch_operations_screen.dart';
import 'invoices_screen.dart';
import 'login_screen.dart';
import 'notifications_screen.dart';
import 'operating_hours_screen.dart';
import 'roadside_assistance_screen.dart';
import 'staff_management_screen.dart';
import 'workshop_chat_screen.dart';

const Color _bmBlue = Color(0xFF1565C0);
const Color _bmNavy = Color(0xFF102A43);
const Color _bmBg = Color(0xFFF5F7FB);

class BranchManagerDashboard extends StatefulWidget {
  const BranchManagerDashboard({
    super.key,
    this.initialProfile,
    this.initialBranch,
  });

  final Map<String, dynamic>? initialProfile;
  final Map<String, dynamic>? initialBranch;

  @override
  State<BranchManagerDashboard> createState() => _BranchManagerDashboardState();
}

class _BranchManagerDashboardState extends State<BranchManagerDashboard> {
  Map<String, dynamic>? _profile;
  Map<String, dynamic>? _branch;
  List<Map<String, dynamic>> _appointments = [];
  List<Map<String, dynamic>> _repairs = [];

  bool _isLoading = true;
  String? _error;

  bool get _isApproved {
    final profile = _profile;
    if (profile == null) return _branch != null;
    if (profile['is_approved'] is bool) {
      return profile['is_approved'] as bool;
    }
    return profile['branch_id'] != null || _branch != null;
  }

  String get _approvalStatus =>
      _profile?['approval_status']?.toString() ?? 'PENDING_ADMIN_APPROVAL';

  @override
  void initState() {
    super.initState();
    _profile = widget.initialProfile != null
        ? Map<String, dynamic>.from(widget.initialProfile!)
        : null;
    _branch = widget.initialBranch != null
        ? Map<String, dynamic>.from(widget.initialBranch!)
        : null;

    if (widget.initialProfile != null && (!_isApproved || _branch != null)) {
      _isLoading = false;
      if (_isApproved && _branch != null) {
        _loadLiveCountsInBackground();
      }
    } else {
      _loadBranchPortal();
    }
  }

  Future<void> _loadLiveCountsInBackground() async {
    if (WidgetsBinding.instance.runtimeType.toString().contains('Test')) return;
    final branchId = int.tryParse(_branch?['id']?.toString() ?? '');
    if (branchId == null) return;
    try {
      final ops = await Future.wait([
        AppointmentService.getAppointments(branchId: branchId),
        RepairService.getRepairJobs(branchId: branchId),
      ]);
      if (!mounted) return;
      setState(() {
        _appointments = ops[0];
        _repairs = ops[1];
      });
    } catch (_) {
      // Keep initial portal view visible if background refresh fails.
    }
  }

  Future<void> _loadBranchPortal() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final profile = await AuthService.getProfile();
      if (!mounted) return;
      _profile = profile;

      final approved = profile['is_approved'] == true;
      if (!approved) {
        setState(() {
          _branch = null;
          _appointments = [];
          _repairs = [];
          _isLoading = false;
        });
        return;
      }

      final branch = await BranchManagerService.getAssignedBranch();
      final branchId = int.tryParse(branch['id']?.toString() ?? '');

      List<Map<String, dynamic>> appts = [];
      List<Map<String, dynamic>> repairs = [];
      if (branchId != null) {
        final ops = await Future.wait([
          AppointmentService.getAppointments(branchId: branchId),
          RepairService.getRepairJobs(branchId: branchId),
        ]);
        appts = ops[0];
        repairs = ops[1];
      }

      if (!mounted) return;
      setState(() {
        _branch = branch;
        _appointments = appts;
        _repairs = repairs;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load branch manager workspace: $error';
      });
    }
  }

  Future<void> _logout() async {
    await AuthService.logout();
    if (!mounted) return;
    Navigator.pushAndRemoveUntil(
      context,
      MaterialPageRoute(builder: (context) => const LoginScreen()),
      (route) => false,
    );
  }

  Widget _buildPendingApprovalView() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Card(
          color: Colors.white,
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(20),
            side: const BorderSide(color: Color(0xFFE3EAF3)),
          ),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const CircleAvatar(
                  radius: 34,
                  backgroundColor: Color(0xFFFFF3E0),
                  child: Icon(
                    Icons.hourglass_top_rounded,
                    color: Colors.orange,
                    size: 36,
                  ),
                ),
                const SizedBox(height: 16),
                const Text(
                  'Pending Admin Approval',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                    color: _bmNavy,
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  'Your Branch Manager account status is currently '
                  '${_approvalStatus.replaceAll('_', ' ')}. '
                  'Once an administrator approves your assignment, your branch tools will unlock automatically.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.blueGrey, height: 1.5),
                ),
                const SizedBox(height: 20),
                ElevatedButton.icon(
                  onPressed: _loadBranchPortal,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: _bmBlue,
                    foregroundColor: Colors.white,
                  ),
                  icon: const Icon(Icons.refresh_rounded),
                  label: const Text('Check Approval Status'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildApprovedPortal() {
    final branch = _branch ?? const <String, dynamic>{};
    final branchId = int.tryParse(branch['id']?.toString() ?? '');
    final branchName = branch['name']?.toString() ?? 'Assigned Branch';
    final workshopName = branch['workshop_name']?.toString() ?? 'Workshop';
    final address = branch['address']?.toString() ?? '';
    final city = branch['city']?.toString() ?? '';

    return RefreshIndicator(
      onRefresh: _loadBranchPortal,
      child: ListView(
        padding: const EdgeInsets.all(18),
        children: [
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF1565C0), Color(0xFF42A5F5)],
              ),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  workshopName,
                  style: const TextStyle(color: Colors.white70, fontSize: 13),
                ),
                const SizedBox(height: 4),
                Text(
                  branchName,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                if (address.isNotEmpty || city.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    [address, city].where((s) => s.isNotEmpty).join(', '),
                    style: const TextStyle(color: Colors.white, fontSize: 13),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 18),
          Row(
            children: [
              Expanded(
                child: _statBox(
                  'Appointments',
                  '${_appointments.length}',
                  Icons.calendar_month_outlined,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _statBox(
                  'Repair Jobs',
                  '${_repairs.length}',
                  Icons.build_circle_outlined,
                ),
              ),
            ],
          ),
          const SizedBox(height: 20),
          const Text(
            'Branch Operations',
            style: TextStyle(
              fontSize: 17,
              fontWeight: FontWeight.bold,
              color: _bmNavy,
            ),
          ),
          const SizedBox(height: 10),
          if (branchId != null) ...[
            _actionTile(
              icon: Icons.group_outlined,
              title: 'Staff & Mechanics',
              subtitle: 'Manage staff and invitations for $branchName',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => StaffManagementScreen(
                      branchId: branchId,
                      branchName: branchName,
                    ),
                  ),
                );
              },
            ),
            _actionTile(
              icon: Icons.schedule_rounded,
              title: 'Operating Hours',
              subtitle: 'Configure weekly schedule for $branchName',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => OperatingHoursScreen(
                      branchId: branchId,
                      branchName: branchName,
                    ),
                  ),
                );
              },
            ),
            _actionTile(
              icon: Icons.receipt_long_outlined,
              title: 'Branch Invoices',
              subtitle: 'Create invoices, upload bills, and record payments',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) =>
                        InvoicesScreen(branchId: branchId, canManage: true),
                  ),
                );
              },
            ),
            _actionTile(
              icon: Icons.calendar_month_outlined,
              title: 'Branch Bookings',
              subtitle:
                  'Confirm, reschedule, reject, and assign mechanics for $branchName',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => BranchBookingsScreen(
                      branchId: branchId,
                      branchName: branchName,
                    ),
                  ),
                ).then((_) {
                  if (mounted) _loadLiveCountsInBackground();
                });
              },
            ),
            _actionTile(
              icon: Icons.build_circle_outlined,
              title: 'Branch Repair Jobs',
              subtitle:
                  'Track repair jobs, submit inspections, and manage tasks',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => BranchRepairsScreen(
                      branchId: branchId,
                      branchName: branchName,
                    ),
                  ),
                ).then((_) {
                  if (mounted) _loadLiveCountsInBackground();
                });
              },
            ),
            _actionTile(
              icon: Icons.design_services_outlined,
              title: 'Services & Departments',
              subtitle:
                  'Manage branch departments and service offerings for $branchName',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => BranchServicesDepartmentsScreen(
                      branchId: branchId,
                      branchName: branchName,
                    ),
                  ),
                );
              },
            ),
            _actionTile(
              icon: Icons.sos_rounded,
              title: 'Roadside Assistance',
              subtitle:
                  'Manage incoming roadside help requests for this branch',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) =>
                        const RoadsideAssistanceScreen(isMechanicMode: true),
                  ),
                );
              },
            ),
          ],
          _actionTile(
            icon: Icons.chat_bubble_outline_rounded,
            title: 'Customer Chat',
            subtitle: 'Respond to customer enquiries',
            onTap: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (context) =>
                      const WorkshopChatScreen(showAppBar: true),
                ),
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _statBox(String label, String value, IconData icon) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFE3EAF3)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: _bmBlue),
          const SizedBox(height: 8),
          Text(
            value,
            style: const TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.bold,
              color: _bmNavy,
            ),
          ),
          Text(label, style: const TextStyle(color: Colors.blueGrey)),
        ],
      ),
    );
  }

  Widget _actionTile({
    required IconData icon,
    required String title,
    required String subtitle,
    required VoidCallback onTap,
  }) {
    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 10),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: Color(0xFFE3EAF3)),
      ),
      child: ListTile(
        leading: Icon(icon, color: _bmBlue),
        title: Text(
          title,
          style: const TextStyle(fontWeight: FontWeight.w600, color: _bmNavy),
        ),
        subtitle: Text(subtitle),
        trailing: const Icon(Icons.chevron_right_rounded),
        onTap: onTap,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _bmBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _bmNavy,
        elevation: 0,
        title: const Text(
          'Branch Manager Portal',
          style: TextStyle(color: _bmNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Notifications',
            icon: const Icon(Icons.notifications_none_rounded),
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (context) => const NotificationsScreen(),
                ),
              );
            },
          ),
          IconButton(
            tooltip: 'Log out',
            icon: const Icon(Icons.logout_rounded),
            onPressed: _logout,
          ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      _error!,
                      textAlign: TextAlign.center,
                      style: const TextStyle(color: Colors.red),
                    ),
                    const SizedBox(height: 12),
                    ElevatedButton(
                      onPressed: _loadBranchPortal,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : _isApproved
          ? _buildApprovedPortal()
          : _buildPendingApprovalView(),
    );
  }
}
