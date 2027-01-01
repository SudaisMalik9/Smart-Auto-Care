import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/auth_service.dart';
import '../services/repair_service.dart';
import 'login_screen.dart';
import 'mechanic_job_details_screen.dart';
import 'notifications_screen.dart';
import 'roadside_assistance_screen.dart';

const Color _mechBlue = Color(0xFF1565C0);
const Color _mechNavy = Color(0xFF102A43);
const Color _mechBg = Color(0xFFF5F7FB);

class MechanicDashboard extends StatefulWidget {
  const MechanicDashboard({
    super.key,
    this.initialAppointments,
    this.initialRepairs,
  });

  final List<Map<String, dynamic>>? initialAppointments;
  final List<Map<String, dynamic>>? initialRepairs;

  @override
  State<MechanicDashboard> createState() => _MechanicDashboardState();
}

class _MechanicDashboardState extends State<MechanicDashboard> {
  int _selectedIndex = 0;

  List<Map<String, dynamic>> _appointments = [];
  List<Map<String, dynamic>> _repairs = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialAppointments != null || widget.initialRepairs != null) {
      _appointments = List<Map<String, dynamic>>.from(
        widget.initialAppointments ?? const [],
      );
      _repairs = List<Map<String, dynamic>>.from(
        widget.initialRepairs ?? const [],
      );
      _isLoading = false;
    } else {
      _loadData();
    }
  }

  Future<void> _loadData() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final results = await Future.wait([
        AppointmentService.getAppointments(),
        RepairService.getRepairJobs(),
      ]);
      if (!mounted) return;
      setState(() {
        _appointments = results[0];
        _repairs = results[1];
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load mechanic workspace: $error';
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _startAppointment(int appointmentId) async {
    try {
      await AppointmentService.startAppointment(appointmentId);
      if (!mounted) return;
      _showMessage('Appointment started.');
      await _loadData();
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to start appointment: $error');
    }
  }

  Future<void> _completeAppointment(int appointmentId) async {
    try {
      await AppointmentService.completeAppointment(appointmentId);
      if (!mounted) return;
      _showMessage('Appointment completed.');
      await _loadData();
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to complete appointment: $error');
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

  Widget _buildAppointmentsTab() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return _buildError();
    }
    if (_appointments.isEmpty) {
      return RefreshIndicator(
        onRefresh: _loadData,
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: const [
            SizedBox(height: 80),
            Icon(Icons.event_available_outlined, size: 64, color: Colors.grey),
            SizedBox(height: 12),
            Text(
              'No assigned appointments.',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.bold,
                color: _mechNavy,
              ),
            ),
          ],
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _loadData,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _appointments.length,
        itemBuilder: (context, index) {
          final appt = _appointments[index];
          final id = int.tryParse(appt['id']?.toString() ?? '');
          final status = (appt['status']?.toString() ?? '').toUpperCase();
          final service = appt['service_name']?.toString() ?? 'Service';
          final customer = appt['customer_name']?.toString() ?? 'Customer';
          final vehicleMap = appt['vehicle_details'];
          final vehicleLabel = vehicleMap is Map
              ? '${vehicleMap['make'] ?? ''} ${vehicleMap['model'] ?? ''} (${vehicleMap['registration_number'] ?? ''})'
                    .trim()
              : 'Vehicle';

          return Card(
            elevation: 0,
            color: Colors.white,
            margin: const EdgeInsets.only(bottom: 12),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: const BorderSide(color: Color(0xFFE3EAF3)),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Text(
                          service,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _mechNavy,
                          ),
                        ),
                      ),
                      Chip(
                        label: Text(
                          appt['status_display']?.toString() ?? status,
                          style: const TextStyle(fontSize: 12),
                        ),
                        backgroundColor: const Color(0xFFEAF3FF),
                        side: BorderSide.none,
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Customer: $customer',
                    style: const TextStyle(color: Colors.blueGrey),
                  ),
                  Text(
                    'Vehicle: $vehicleLabel',
                    style: const TextStyle(color: Colors.blueGrey),
                  ),
                  if (id != null &&
                      (status == 'CONFIRMED' || status == 'IN_PROGRESS')) ...[
                    const SizedBox(height: 12),
                    Align(
                      alignment: Alignment.centerRight,
                      child: status == 'CONFIRMED'
                          ? ElevatedButton(
                              onPressed: () => _startAppointment(id),
                              style: ElevatedButton.styleFrom(
                                backgroundColor: _mechBlue,
                                foregroundColor: Colors.white,
                              ),
                              child: const Text('Start Service'),
                            )
                          : ElevatedButton(
                              onPressed: () => _completeAppointment(id),
                              style: ElevatedButton.styleFrom(
                                backgroundColor: Colors.green,
                                foregroundColor: Colors.white,
                              ),
                              child: const Text('Mark Completed'),
                            ),
                    ),
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildRepairsTab() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return _buildError();
    }
    if (_repairs.isEmpty) {
      return RefreshIndicator(
        onRefresh: _loadData,
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: const [
            SizedBox(height: 80),
            Icon(Icons.build_circle_outlined, size: 64, color: Colors.grey),
            SizedBox(height: 12),
            Text(
              'No assigned repair jobs.',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.bold,
                color: _mechNavy,
              ),
            ),
          ],
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _loadData,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _repairs.length,
        itemBuilder: (context, index) {
          final job = _repairs[index];
          final id = int.tryParse(job['id']?.toString() ?? '');
          final jobNumber = job['job_number']?.toString() ?? 'Repair';
          final vehicle = job['vehicle_name']?.toString() ?? 'Vehicle';
          final status = job['status']?.toString() ?? 'VEHICLE_RECEIVED';

          return Card(
            elevation: 0,
            color: Colors.white,
            margin: const EdgeInsets.only(bottom: 12),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: const BorderSide(color: Color(0xFFE3EAF3)),
            ),
            child: ListTile(
              onTap: () {
                Navigator.push<void>(
                  context,
                  MaterialPageRoute(
                    builder: (context) => MechanicJobDetailsScreen(
                      repairId: id,
                      jobId: jobNumber,
                      customerName: job['customer_name']?.toString(),
                      vehicle: vehicle,
                      registrationNumber: job['registration_number']
                          ?.toString(),
                      workshopName: job['branch_name']?.toString(),
                      description: job['customer_concern']?.toString(),
                      status: status,
                    ),
                  ),
                ).then((_) {
                  if (mounted && widget.initialRepairs == null) {
                    _loadData();
                  }
                });
              },
              leading: const CircleAvatar(
                backgroundColor: Color(0xFFEAF3FF),
                child: Icon(Icons.build_rounded, color: _mechBlue),
              ),
              title: Text(
                jobNumber,
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  color: _mechNavy,
                ),
              ),
              subtitle: Text('$vehicle • ${status.replaceAll('_', ' ')}'),
              trailing: const Icon(Icons.chevron_right_rounded),
            ),
          );
        },
      ),
    );
  }

  Widget _buildError() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              _error ?? 'Error loading data',
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.red),
            ),
            const SizedBox(height: 12),
            ElevatedButton(onPressed: _loadData, child: const Text('Retry')),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      _buildAppointmentsTab(),
      _buildRepairsTab(),
      const RoadsideAssistanceScreen(isMechanicMode: true),
    ];

    return Scaffold(
      backgroundColor: _mechBg,
      appBar: _selectedIndex == 2
          ? null
          : AppBar(
              backgroundColor: Colors.white,
              foregroundColor: _mechNavy,
              elevation: 0,
              title: const Text(
                'Mechanic Workspace',
                style: TextStyle(color: _mechNavy, fontWeight: FontWeight.bold),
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
      body: SafeArea(
        child: IndexedStack(index: _selectedIndex, children: pages),
      ),
      bottomNavigationBar: NavigationBar(
        backgroundColor: Colors.white,
        selectedIndex: _selectedIndex,
        indicatorColor: const Color(0xFFE7F0FF),
        onDestinationSelected: (index) =>
            setState(() => _selectedIndex = index),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.calendar_month_outlined),
            label: 'Appointments',
          ),
          NavigationDestination(
            icon: Icon(Icons.build_outlined),
            label: 'Repairs',
          ),
          NavigationDestination(
            icon: Icon(Icons.sos_rounded),
            label: 'Assistance',
          ),
        ],
      ),
    );
  }
}
