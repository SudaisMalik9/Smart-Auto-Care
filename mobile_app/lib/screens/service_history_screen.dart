import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/repair_service.dart';
import 'service_tracking_screen.dart';
import 'workshop_reviews_screen.dart';

const Color _primaryBlue = Color(0xFF1565C0);
const Color _backgroundColor = Color(0xFFF5F7FB);
const Color _navyColor = Color(0xFF102A43);

class ServiceHistoryScreen extends StatefulWidget {
  const ServiceHistoryScreen({super.key});

  @override
  State<ServiceHistoryScreen> createState() => _ServiceHistoryScreenState();
}

class _ServiceHistoryScreenState extends State<ServiceHistoryScreen> {
  String _selectedFilter = 'All';
  bool _showRepairs = false;
  bool _isLoading = true;
  String? _error;

  List<Map<String, dynamic>> _appointments = [];
  List<Map<String, dynamic>> _repairs = [];

  static const List<String> _filters = [
    'All',
    'Pending',
    'Confirmed',
    'In Progress',
    'Completed',
    'Cancelled',
  ];

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  Future<void> _loadHistory() async {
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
        _error = 'Unable to load service history: $error';
      });
    }
  }

  String _statusLabel(Map<String, dynamic> record) {
    final display = record['status_display']?.toString().trim() ?? '';
    if (display.isNotEmpty) return display;

    switch ((record['status']?.toString() ?? '').toUpperCase()) {
      case 'PENDING':
        return 'Pending';
      case 'CONFIRMED':
        return 'Confirmed';
      case 'IN_PROGRESS':
        return 'In Progress';
      case 'COMPLETED':
        return 'Completed';
      case 'CANCELLED':
        return 'Cancelled';
      case 'REJECTED':
        return 'Rejected';
      default:
        return record['status']?.toString() ?? 'Unknown';
    }
  }

  List<Map<String, dynamic>> get _filteredRecords {
    if (_selectedFilter == 'All') return _appointments;

    final target = _selectedFilter.toLowerCase();
    return _appointments.where((record) {
      final label = _statusLabel(record).toLowerCase();
      final raw = (record['status']?.toString() ?? '').toLowerCase().replaceAll(
        '_',
        ' ',
      );
      return label == target || raw == target;
    }).toList();
  }

  Color _statusColor(String status) {
    final normalized = status.toLowerCase();
    if (normalized.contains('complete')) return Colors.green;
    if (normalized.contains('progress') || normalized.contains('pending')) {
      return Colors.orange;
    }
    if (normalized.contains('confirm')) return _primaryBlue;
    if (normalized.contains('cancel') || normalized.contains('reject')) {
      return Colors.red;
    }
    return Colors.blueGrey;
  }

  IconData _statusIcon(String status) {
    final normalized = status.toLowerCase();
    if (normalized.contains('complete')) return Icons.check_circle_outline;
    if (normalized.contains('progress') || normalized.contains('pending')) {
      return Icons.pending_actions;
    }
    if (normalized.contains('confirm')) return Icons.event_available_outlined;
    if (normalized.contains('cancel') || normalized.contains('reject')) {
      return Icons.cancel_outlined;
    }
    return Icons.info_outline;
  }

  String _formatDate(String? iso) {
    if (iso == null || iso.isEmpty) return 'Not scheduled';
    final dt = DateTime.tryParse(iso)?.toLocal();
    if (dt == null) return iso;
    final hh = dt.hour.toString().padLeft(2, '0');
    final mm = dt.minute.toString().padLeft(2, '0');
    return '${dt.day}/${dt.month}/${dt.year} $hh:$mm';
  }

  String _vehicleLabel(Map<String, dynamic> record) {
    final vehicle = record['vehicle_details'];
    if (vehicle is Map) {
      final make = vehicle['make']?.toString() ?? '';
      final model = vehicle['model']?.toString() ?? '';
      final reg = vehicle['registration_number']?.toString() ?? '';
      final name = '$make $model'.trim();
      return reg.isNotEmpty ? '$name ($reg)' : name;
    }
    return 'Vehicle';
  }

  String _workshopLabel(Map<String, dynamic> record) {
    final workshop = record['workshop_name']?.toString() ?? 'Workshop';
    final branch = record['branch_name']?.toString() ?? '';
    return branch.isNotEmpty ? '$workshop - $branch' : workshop;
  }

  Future<void> _openTracking(Map<String, dynamic> record) async {
    final id = int.tryParse(record['id']?.toString() ?? '');
    await Navigator.push<void>(
      context,
      MaterialPageRoute(
        builder: (context) => ServiceTrackingScreen(
          appointmentId: id,
          bookingId: id != null ? '#$id' : null,
          vehicle: _vehicleLabel(record),
          workshop: _workshopLabel(record),
          service: record['service_name']?.toString() ?? 'Service',
          mechanic:
              record['assigned_mechanic_name']?.toString() ??
              'Not assigned yet',
          currentStatus: _statusLabel(record),
        ),
      ),
    );
    if (mounted) {
      _loadHistory();
    }
  }

  Widget _buildServiceCard(Map<String, dynamic> record) {
    final status = _statusLabel(record);
    final statusColor = _statusColor(status);
    final serviceName = record['service_name']?.toString() ?? 'Service';
    final preferredDate = _formatDate(record['preferred_datetime']?.toString());
    final scheduledDate = record['scheduled_datetime'] != null
        ? _formatDate(record['scheduled_datetime']?.toString())
        : null;

    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 14),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF1)),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () => _openTracking(record),
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(11),
                    decoration: BoxDecoration(
                      color: _primaryBlue.withValues(alpha: 0.10),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: const Icon(
                      Icons.build_circle_outlined,
                      color: _primaryBlue,
                      size: 26,
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          serviceName,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _navyColor,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          _vehicleLabel(record),
                          style: const TextStyle(
                            color: Colors.blueGrey,
                            fontSize: 13,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 5,
                    ),
                    decoration: BoxDecoration(
                      color: statusColor.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(_statusIcon(status), size: 14, color: statusColor),
                        const SizedBox(width: 4),
                        Text(
                          status,
                          style: TextStyle(
                            color: statusColor,
                            fontSize: 12,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              _infoRow(Icons.store_outlined, _workshopLabel(record)),
              _infoRow(
                Icons.calendar_today_outlined,
                scheduledDate != null
                    ? 'Scheduled: $scheduledDate'
                    : 'Preferred: $preferredDate',
              ),
              const SizedBox(height: 4),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  if ((record['status']?.toString().toUpperCase() ?? '') ==
                          'COMPLETED' &&
                      int.tryParse(record['workshop_id']?.toString() ?? '') !=
                          null)
                    TextButton.icon(
                      onPressed: () {
                        final wid = int.parse(record['workshop_id'].toString());
                        final apptId = int.tryParse(
                          record['id']?.toString() ?? '',
                        );
                        WorkshopReviewsScreen.showLeaveReviewDialog(
                          context,
                          workshopId: wid,
                          workshopName:
                              record['workshop_name']?.toString() ?? 'Workshop',
                          appointmentId: apptId,
                        );
                      },
                      icon: const Icon(
                        Icons.star_outline_rounded,
                        size: 16,
                        color: Colors.amber,
                      ),
                      label: const Text('Leave a Review'),
                    )
                  else
                    const SizedBox.shrink(),
                  const Text(
                    'Tap to track progress →',
                    style: TextStyle(
                      color: _primaryBlue,
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _infoRow(IconData icon, String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        children: [
          Icon(icon, size: 17, color: Colors.blueGrey),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              text,
              style: const TextStyle(color: Colors.blueGrey, fontSize: 13),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildRepairCard(Map<String, dynamic> repair) {
    final repairId = int.tryParse(repair['id']?.toString() ?? '');
    final status = repair['status']?.toString() ?? 'VEHICLE_RECEIVED';
    final color = _statusColor(status);
    final jobNumber = repair['job_number']?.toString() ?? 'Repair';
    final vehicle = repair['vehicle_name']?.toString() ?? 'Vehicle';
    final workshop = repair['workshop_name']?.toString() ?? 'Workshop';
    final branch = repair['branch_name']?.toString() ?? '';
    final fullWorkshop = branch.isNotEmpty ? '$workshop - $branch' : workshop;

    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 14),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF1)),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () {
          Navigator.push<void>(
            context,
            MaterialPageRoute(
              builder: (context) => ServiceTrackingScreen(
                repairId: repairId,
                bookingId: jobNumber,
                vehicle: vehicle,
                workshop: fullWorkshop,
                service: repair['customer_concern']?.toString() ?? 'Repair Job',
                currentStatus: status,
              ),
            ),
          ).then((_) {
            if (mounted) _loadHistory();
          });
        },
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    child: Text(
                      jobNumber,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: _navyColor,
                      ),
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 5,
                    ),
                    decoration: BoxDecoration(
                      color: color.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: Text(
                      status.replaceAll('_', ' '),
                      style: TextStyle(
                        color: color,
                        fontSize: 12,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              _infoRow(Icons.directions_car_outlined, vehicle),
              _infoRow(Icons.store_outlined, fullWorkshop),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  if (status.toUpperCase() == 'COMPLETED' &&
                      int.tryParse(repair['workshop_id']?.toString() ?? '') !=
                          null)
                    TextButton.icon(
                      onPressed: () {
                        final wid = int.parse(repair['workshop_id'].toString());
                        WorkshopReviewsScreen.showLeaveReviewDialog(
                          context,
                          workshopId: wid,
                          workshopName: workshop,
                          repairJobId: repairId,
                        );
                      },
                      icon: const Icon(
                        Icons.star_outline_rounded,
                        size: 16,
                        color: Colors.amber,
                      ),
                      label: const Text('Leave a Review'),
                    )
                  else
                    const SizedBox.shrink(),
                  const Text(
                    'Tap to view repair & approvals →',
                    style: TextStyle(
                      color: _primaryBlue,
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final records = _filteredRecords;

    return Scaffold(
      backgroundColor: _backgroundColor,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _navyColor,
        elevation: 0,
        title: const Text(
          'Service History',
          style: TextStyle(color: _navyColor, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadHistory,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadHistory,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: ChoiceChip(
                      label: Text('Appointments (${_appointments.length})'),
                      selected: !_showRepairs,
                      onSelected: (_) => setState(() => _showRepairs = false),
                      selectedColor: _primaryBlue,
                      backgroundColor: Colors.white,
                      labelStyle: TextStyle(
                        color: !_showRepairs ? Colors.white : _navyColor,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: ChoiceChip(
                      label: Text('Repairs (${_repairs.length})'),
                      selected: _showRepairs,
                      onSelected: (_) => setState(() => _showRepairs = true),
                      selectedColor: _primaryBlue,
                      backgroundColor: Colors.white,
                      labelStyle: TextStyle(
                        color: _showRepairs ? Colors.white : _navyColor,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              if (!_showRepairs) ...[
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: _filters.map((filter) {
                      final selected = _selectedFilter == filter;
                      return Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(filter),
                          selected: selected,
                          onSelected: (_) {
                            setState(() => _selectedFilter = filter);
                          },
                          selectedColor: _primaryBlue,
                          backgroundColor: Colors.white,
                          labelStyle: TextStyle(
                            color: selected ? Colors.white : _navyColor,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      );
                    }).toList(),
                  ),
                ),
                const SizedBox(height: 14),
              ],
              Expanded(
                child: _isLoading
                    ? const Center(child: CircularProgressIndicator())
                    : _error != null
                    ? Center(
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
                              onPressed: _loadHistory,
                              child: const Text('Retry'),
                            ),
                          ],
                        ),
                      )
                    : _showRepairs
                    ? (_repairs.isEmpty
                          ? ListView(
                              children: const [
                                SizedBox(height: 80),
                                Icon(
                                  Icons.build_circle_outlined,
                                  size: 64,
                                  color: Colors.blueGrey,
                                ),
                                SizedBox(height: 14),
                                Text(
                                  'No repair jobs found.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    fontSize: 16,
                                    fontWeight: FontWeight.bold,
                                    color: _navyColor,
                                  ),
                                ),
                              ],
                            )
                          : ListView.builder(
                              itemCount: _repairs.length,
                              itemBuilder: (context, index) =>
                                  _buildRepairCard(_repairs[index]),
                            ))
                    : records.isEmpty
                    ? ListView(
                        children: const [
                          SizedBox(height: 80),
                          Icon(
                            Icons.history_toggle_off,
                            size: 64,
                            color: Colors.blueGrey,
                          ),
                          SizedBox(height: 14),
                          Text(
                            'No service records found.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                              color: _navyColor,
                            ),
                          ),
                          SizedBox(height: 6),
                          Text(
                            'Your booked and completed appointments will appear here.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: Colors.blueGrey),
                          ),
                        ],
                      )
                    : ListView.builder(
                        itemCount: records.length,
                        itemBuilder: (context, index) =>
                            _buildServiceCard(records[index]),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
