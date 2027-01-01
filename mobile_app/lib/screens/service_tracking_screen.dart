import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/repair_service.dart';

const Color _primaryBlue = Color(0xFF1565C0);
const Color _backgroundColor = Color(0xFFF5F7FB);
const Color _navyColor = Color(0xFF102A43);

class ServiceTrackingScreen extends StatefulWidget {
  const ServiceTrackingScreen({
    super.key,
    this.appointmentId,
    this.repairId,
    this.bookingId,
    this.vehicle,
    this.workshop,
    this.service,
    this.mechanic,
    this.currentStatus,
    this.initialApprovals,
  });

  final int? appointmentId;
  final int? repairId;
  final String? bookingId;
  final String? vehicle;
  final String? workshop;
  final String? service;
  final String? mechanic;
  final String? currentStatus;
  final List<Map<String, dynamic>>? initialApprovals;

  @override
  State<ServiceTrackingScreen> createState() => _ServiceTrackingScreenState();
}

class _ServiceTrackingScreenState extends State<ServiceTrackingScreen> {
  String _bookingId = '';
  String _vehicle = '';
  String _workshop = '';
  String _service = '';
  String _mechanic = '';
  String _currentStatus = '';
  String _rawStatus = '';
  List<Map<String, dynamic>> _statusHistory = [];
  List<Map<String, dynamic>> _approvals = [];

  bool _isLoading = false;
  bool _isSubmittingApproval = false;
  String? _error;

  static const List<String> _timelineSteps = [
    'Booking Requested',
    'Booking Confirmed',
    'Service In Progress',
    'Service Completed',
  ];

  int get _currentStep {
    switch (_rawStatus.toUpperCase()) {
      case 'PENDING':
      case 'VEHICLE_RECEIVED':
      case 'ALTERNATIVE_PROPOSED':
      case 'CUSTOMER_RESPONSE_REQUIRED':
        return 0;
      case 'CONFIRMED':
      case 'INSPECTION':
      case 'AWAITING_CUSTOMER_APPROVAL':
      case 'AWAITING_PARTS':
        return 1;
      case 'IN_PROGRESS':
      case 'QUALITY_CHECK':
        return 2;
      case 'COMPLETED':
        return 3;
      case 'CANCELLED':
      case 'REJECTED':
        return -1;
      default:
        switch (_currentStatus) {
          case 'Booking Requested':
          case 'Pending':
          case 'Vehicle Received':
            return 0;
          case 'Booking Confirmed':
          case 'Confirmed':
          case 'Inspection':
          case 'Awaiting Customer Approval':
          case 'Awaiting Parts':
            return 1;
          case 'Service In Progress':
          case 'In Progress':
          case 'Quality Inspection':
          case 'Quality Check':
            return 2;
          case 'Service Completed':
          case 'Completed':
            return 3;
          default:
            return -1;
        }
    }
  }

  @override
  void initState() {
    super.initState();
    _bookingId =
        widget.bookingId ??
        (widget.repairId != null
            ? 'REP-${widget.repairId}'
            : widget.appointmentId != null
            ? '#${widget.appointmentId}'
            : 'N/A');
    _vehicle = widget.vehicle ?? 'Vehicle';
    _workshop = widget.workshop ?? 'Workshop';
    _service = widget.service ?? 'Service';
    _mechanic = widget.mechanic ?? 'Not assigned yet';
    _currentStatus = widget.currentStatus != null
        ? _formatStatus(widget.currentStatus!)
        : 'Pending';
    _rawStatus = widget.currentStatus ?? '';
    if (widget.initialApprovals != null) {
      _approvals = widget.initialApprovals!
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
    }

    if (widget.repairId != null) {
      _loadRepairDetails();
    } else if (widget.appointmentId != null) {
      _loadAppointmentDetails();
    }
  }

  Future<void> _loadDetails() async {
    if (widget.repairId != null) {
      await _loadRepairDetails();
    } else if (widget.appointmentId != null) {
      await _loadAppointmentDetails();
    }
  }

  Future<void> _loadRepairDetails() async {
    final id = widget.repairId;
    if (id == null) return;

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final data = await RepairService.getRepairJobDetails(id);
      if (!mounted) return;

      final workshopName = data['workshop_name']?.toString() ?? _workshop;
      final branchName = data['branch_name']?.toString() ?? '';
      final fullWorkshop = branchName.isNotEmpty
          ? '$workshopName - $branchName'
          : workshopName;
      final vehicleName = data['vehicle_name']?.toString() ?? _vehicle;
      final reg = data['registration_number']?.toString() ?? '';
      final mechanicName = data['mechanic_name']?.toString().trim();

      final rawHistory = data['status_history'] is List
          ? (data['status_history'] as List)
                .map((item) => Map<String, dynamic>.from(item as Map))
                .toList()
          : <Map<String, dynamic>>[];

      final rawApprovals = data['approvals'] is List
          ? (data['approvals'] as List)
                .map((item) => Map<String, dynamic>.from(item as Map))
                .toList()
          : <Map<String, dynamic>>[];

      setState(() {
        _bookingId = data['job_number']?.toString() ?? 'REP-$id';
        _vehicle = reg.isNotEmpty && !vehicleName.contains(reg)
            ? '$vehicleName ($reg)'
            : vehicleName;
        _workshop = fullWorkshop;
        _service = data['customer_concern']?.toString().isNotEmpty == true
            ? data['customer_concern'].toString()
            : 'Repair Job';
        _mechanic = (mechanicName != null && mechanicName.isNotEmpty)
            ? mechanicName
            : 'Not assigned yet';
        _rawStatus = data['status']?.toString() ?? '';
        _currentStatus = _formatStatus(_rawStatus);
        _statusHistory = rawHistory;
        _approvals = rawApprovals;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Could not load repair tracking details: $error';
      });
    }
  }

  Future<void> _respondToApproval(
    Map<String, dynamic> approval,
    String decision,
  ) async {
    final approvalId = int.tryParse(approval['id']?.toString() ?? '');
    if (approvalId == null || _isSubmittingApproval) return;

    if (widget.initialApprovals != null || widget.repairId == null) {
      setState(() => approval['decision'] = decision);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            decision == 'APPROVED'
                ? 'Inspection estimate approved.'
                : 'Inspection estimate declined.',
          ),
        ),
      );
      return;
    }

    setState(() => _isSubmittingApproval = true);
    try {
      await RepairService.respondToApproval(
        repairId: widget.repairId!,
        approvalId: approvalId,
        decision: decision,
      );
      if (!mounted) return;
      setState(() => _isSubmittingApproval = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            decision == 'APPROVED'
                ? 'Inspection estimate approved.'
                : 'Inspection estimate declined.',
          ),
        ),
      );
      await _loadRepairDetails();
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSubmittingApproval = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to submit decision: $error')),
      );
    }
  }

  Future<void> _loadAppointmentDetails() async {
    final id = widget.appointmentId;
    if (id == null) return;

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final data = await AppointmentService.getAppointmentDetails(id);
      if (!mounted) return;

      final vehicleMap = data['vehicle_details'] is Map
          ? Map<String, dynamic>.from(data['vehicle_details'] as Map)
          : <String, dynamic>{};

      final make = vehicleMap['make']?.toString() ?? '';
      final model = vehicleMap['model']?.toString() ?? '';
      final reg = vehicleMap['registration_number']?.toString() ?? '';
      final vehicleLabel = '$make $model'.trim();
      final fullVehicle = reg.isNotEmpty
          ? '$vehicleLabel ($reg)'
          : (vehicleLabel.isNotEmpty ? vehicleLabel : _vehicle);

      final workshopName = data['workshop_name']?.toString() ?? _workshop;
      final branchName = data['branch_name']?.toString() ?? '';
      final fullWorkshop = branchName.isNotEmpty
          ? '$workshopName - $branchName'
          : workshopName;

      final mechanicName = data['assigned_mechanic_name']?.toString().trim();

      final rawHistory = data['status_history'] is List
          ? (data['status_history'] as List)
                .map((item) => Map<String, dynamic>.from(item as Map))
                .toList()
          : <Map<String, dynamic>>[];

      setState(() {
        _bookingId = '#${data['id'] ?? id}';
        _vehicle = fullVehicle;
        _workshop = fullWorkshop;
        _service = data['service_name']?.toString() ?? _service;
        _mechanic = (mechanicName != null && mechanicName.isNotEmpty)
            ? mechanicName
            : 'Not assigned yet';
        _rawStatus = data['status']?.toString() ?? '';
        _currentStatus =
            data['status_display']?.toString() ?? _formatStatus(_rawStatus);
        _statusHistory = rawHistory;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Could not load live tracking details: $error';
      });
    }
  }

  String _formatStatus(String status) {
    switch (status.toUpperCase()) {
      case 'PENDING':
        return 'Pending';
      case 'CONFIRMED':
        return 'Confirmed';
      case 'VEHICLE_RECEIVED':
        return 'Vehicle Received';
      case 'INSPECTION':
        return 'Inspection';
      case 'AWAITING_CUSTOMER_APPROVAL':
        return 'Awaiting Customer Approval';
      case 'AWAITING_PARTS':
        return 'Awaiting Parts';
      case 'IN_PROGRESS':
        return 'In Progress';
      case 'QUALITY_CHECK':
        return 'Quality Check';
      case 'COMPLETED':
        return 'Completed';
      case 'CANCELLED':
        return 'Cancelled';
      case 'REJECTED':
        return 'Rejected';
      default:
        return status.isEmpty ? 'Pending' : status;
    }
  }

  Color _statusColor() {
    final normalized = _rawStatus.toUpperCase();
    if (normalized == 'COMPLETED' || _currentStatus == 'Service Completed') {
      return Colors.green;
    }
    if (normalized == 'CANCELLED' ||
        normalized == 'REJECTED' ||
        _currentStatus == 'Cancelled') {
      return Colors.red;
    }
    if (normalized == 'CONFIRMED' || normalized == 'QUALITY_CHECK') {
      return _primaryBlue;
    }
    if (normalized == 'VEHICLE_RECEIVED') {
      return Colors.blueGrey;
    }
    return Colors.orange;
  }

  String _formatTimestamp(String? value) {
    if (value == null || value.isEmpty) return '';
    final dt = DateTime.tryParse(value)?.toLocal();
    if (dt == null) return value;
    final hh = dt.hour.toString().padLeft(2, '0');
    final mm = dt.minute.toString().padLeft(2, '0');
    return '${dt.day}/${dt.month}/${dt.year} $hh:$mm';
  }

  Widget _informationCard() {
    return Card(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF1)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Booking Information',
              style: TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.bold,
                color: _navyColor,
              ),
            ),
            const SizedBox(height: 16),
            _detailRow(
              Icons.confirmation_number_outlined,
              'Booking ID',
              _bookingId,
            ),
            _detailRow(Icons.directions_car_outlined, 'Vehicle', _vehicle),
            _detailRow(Icons.build_outlined, 'Service', _service),
            _detailRow(Icons.store_outlined, 'Workshop', _workshop),
            _detailRow(Icons.engineering_outlined, 'Mechanic', _mechanic),
          ],
        ),
      ),
    );
  }

  Widget _detailRow(IconData icon, String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 20, color: _primaryBlue),
          const SizedBox(width: 10),
          SizedBox(
            width: 96,
            child: Text(
              label,
              style: const TextStyle(
                color: Colors.blueGrey,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(
                color: _navyColor,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _progressCard() {
    final activeStep = _currentStep;
    final statusColor = _statusColor();

    return Card(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF1)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Service Progress',
                  style: TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: _navyColor,
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: statusColor.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    _currentStatus,
                    style: TextStyle(
                      color: statusColor,
                      fontWeight: FontWeight.bold,
                      fontSize: 12,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 18),
            if (activeStep < 0)
              Text(
                'This booking is currently marked as $_currentStatus.',
                style: const TextStyle(color: Colors.redAccent),
              )
            else
              Column(
                children: List.generate(_timelineSteps.length, (index) {
                  final completed = index <= activeStep;
                  final isLast = index == _timelineSteps.length - 1;

                  return Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Column(
                        children: [
                          CircleAvatar(
                            radius: 14,
                            backgroundColor: completed
                                ? _primaryBlue
                                : const Color(0xFFE2E8F0),
                            child: Icon(
                              completed
                                  ? Icons.check_rounded
                                  : Icons.circle_outlined,
                              size: 16,
                              color: completed ? Colors.white : Colors.blueGrey,
                            ),
                          ),
                          if (!isLast)
                            Container(
                              width: 2,
                              height: 30,
                              color: index < activeStep
                                  ? _primaryBlue
                                  : const Color(0xFFE2E8F0),
                            ),
                        ],
                      ),
                      const SizedBox(width: 12),
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(
                          _timelineSteps[index],
                          style: TextStyle(
                            fontSize: 15,
                            fontWeight: completed
                                ? FontWeight.bold
                                : FontWeight.normal,
                            color: completed ? _navyColor : Colors.blueGrey,
                          ),
                        ),
                      ),
                    ],
                  );
                }),
              ),
          ],
        ),
      ),
    );
  }

  Widget _approvalsCard() {
    if (_approvals.isEmpty) return const SizedBox.shrink();

    return Card(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF1)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Inspection Estimates & Approvals',
              style: TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.bold,
                color: _navyColor,
              ),
            ),
            const SizedBox(height: 14),
            ..._approvals.map((approval) {
              final findings =
                  approval['inspection_findings']?.toString() ??
                  'Inspection estimate';
              final amount = approval['amount']?.toString() ?? '0';
              final decision = (approval['decision']?.toString() ?? 'PENDING')
                  .toUpperCase();
              final isPending = decision == 'PENDING';

              return Container(
                margin: const EdgeInsets.only(bottom: 12),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFFE2E8F0)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            findings,
                            style: const TextStyle(
                              fontWeight: FontWeight.w600,
                              color: _navyColor,
                            ),
                          ),
                        ),
                        Text(
                          decision,
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.bold,
                            color: decision == 'APPROVED'
                                ? Colors.green
                                : decision == 'DECLINED'
                                ? Colors.red
                                : Colors.orange,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Estimated Cost: Rs. $amount',
                      style: const TextStyle(
                        color: _primaryBlue,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    if (isPending) ...[
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          ElevatedButton(
                            onPressed: _isSubmittingApproval
                                ? null
                                : () =>
                                      _respondToApproval(approval, 'APPROVED'),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: Colors.green,
                              foregroundColor: Colors.white,
                            ),
                            child: const Text('Approve'),
                          ),
                          const SizedBox(width: 10),
                          OutlinedButton(
                            onPressed: _isSubmittingApproval
                                ? null
                                : () =>
                                      _respondToApproval(approval, 'DECLINED'),
                            style: OutlinedButton.styleFrom(
                              foregroundColor: Colors.red,
                            ),
                            child: const Text('Decline'),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              );
            }),
          ],
        ),
      ),
    );
  }

  Widget _historyCard() {
    if (_statusHistory.isEmpty) return const SizedBox.shrink();

    return Card(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF1)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Status Updates',
              style: TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.bold,
                color: _navyColor,
              ),
            ),
            const SizedBox(height: 14),
            ..._statusHistory.map((entry) {
              final newStatus = entry['new_status']?.toString() ?? '';
              final note = entry['note']?.toString() ?? '';
              final changedAt = _formatTimestamp(
                entry['created_at']?.toString(),
              );
              return Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.history, size: 18, color: _primaryBlue),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _formatStatus(newStatus),
                            style: const TextStyle(
                              fontWeight: FontWeight.w600,
                              color: _navyColor,
                            ),
                          ),
                          if (note.isNotEmpty)
                            Text(
                              note,
                              style: const TextStyle(
                                color: Colors.blueGrey,
                                fontSize: 13,
                              ),
                            ),
                          if (changedAt.isNotEmpty)
                            Text(
                              changedAt,
                              style: const TextStyle(
                                color: Colors.grey,
                                fontSize: 12,
                              ),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
              );
            }),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _backgroundColor,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _navyColor,
        elevation: 0,
        title: const Text(
          'Service Tracking',
          style: TextStyle(color: _navyColor, fontWeight: FontWeight.bold),
        ),
        actions: [
          if (widget.appointmentId != null || widget.repairId != null)
            IconButton(
              tooltip: 'Refresh status',
              icon: const Icon(Icons.refresh_rounded),
              onPressed: _loadDetails,
            ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _loadDetails,
              child: ListView(
                padding: const EdgeInsets.all(18),
                children: [
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 14),
                      child: Text(
                        _error!,
                        style: const TextStyle(color: Colors.red),
                      ),
                    ),
                  _informationCard(),
                  const SizedBox(height: 16),
                  _progressCard(),
                  const SizedBox(height: 16),
                  _approvalsCard(),
                  if (_approvals.isNotEmpty) const SizedBox(height: 16),
                  _historyCard(),
                ],
              ),
            ),
    );
  }
}
