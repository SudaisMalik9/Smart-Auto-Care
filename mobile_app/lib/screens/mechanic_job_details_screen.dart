import 'package:material_ui/material_ui.dart';

import '../services/repair_service.dart';

const Color _primaryBlue = Color(0xFF1565C0);
const Color _backgroundColor = Color(0xFFF5F7FB);
const Color _navyColor = Color(0xFF102A43);

class MechanicJobDetailsScreen extends StatefulWidget {
  const MechanicJobDetailsScreen({
    super.key,
    this.repairId,
    this.jobId,
    this.customerName,
    this.vehicle,
    this.registrationNumber,
    this.serviceName,
    this.description,
    this.bookingDate,
    this.workshopName,
    this.status,
  });

  final int? repairId;
  final String? jobId;
  final String? customerName;
  final String? vehicle;
  final String? registrationNumber;
  final String? serviceName;
  final String? description;
  final String? bookingDate;
  final String? workshopName;
  final String? status;

  @override
  State<MechanicJobDetailsScreen> createState() =>
      _MechanicJobDetailsScreenState();
}

class _MechanicJobDetailsScreenState extends State<MechanicJobDetailsScreen> {
  String _status = 'VEHICLE_RECEIVED';
  String _jobId = '';
  String _customerName = '';
  String _vehicle = '';
  String _registrationNumber = '';
  String _serviceName = '';
  String _description = '';
  String _bookingDate = '';
  String _workshopName = '';

  List<Map<String, dynamic>> _tasks = [];
  List<Map<String, dynamic>> _inspections = [];

  bool _isLoading = false;
  bool _isUpdating = false;
  String? _error;

  static const List<String> _availableStatuses = [
    'VEHICLE_RECEIVED',
    'INSPECTION',
    'AWAITING_CUSTOMER_APPROVAL',
    'AWAITING_PARTS',
    'IN_PROGRESS',
    'QUALITY_CHECK',
    'COMPLETED',
    'CANCELLED',
  ];

  @override
  void initState() {
    super.initState();

    _jobId =
        widget.jobId ??
        (widget.repairId != null ? 'REP-${widget.repairId}' : 'N/A');
    _customerName = widget.customerName ?? 'Customer';
    _vehicle = widget.vehicle ?? 'Vehicle';
    _registrationNumber = widget.registrationNumber ?? 'Not provided';
    _serviceName = widget.serviceName ?? 'Repair Service';
    _description = widget.description ?? 'No concern notes provided.';
    _bookingDate = widget.bookingDate ?? 'Not scheduled';
    _workshopName = widget.workshopName ?? 'Workshop';
    _status = widget.status ?? 'VEHICLE_RECEIVED';

    if (widget.repairId != null) {
      _loadRepairJob();
    }
  }

  Future<void> _loadRepairJob() async {
    final id = widget.repairId;
    if (id == null) return;

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final results = await Future.wait([
        RepairService.getRepairJobDetails(id),
        RepairService.getTasks(id),
        RepairService.getInspections(id)
            .catchError((_) => <Map<String, dynamic>>[]),
      ]);

      final data = results[0] as Map<String, dynamic>;
      final tasks = results[1] as List<Map<String, dynamic>>;
      final inspections = results[2] as List<Map<String, dynamic>>;

      if (!mounted) return;

      final vehicleInfo = data['vehicle_details'];
      String vehicleLabel = _vehicle;
      String regLabel = _registrationNumber;
      if (vehicleInfo is Map) {
        final make = vehicleInfo['make']?.toString() ?? '';
        final model = vehicleInfo['model']?.toString() ?? '';
        final joined = '$make $model'.trim();
        if (joined.isNotEmpty) vehicleLabel = joined;
        final reg = vehicleInfo['registration_number']?.toString() ?? '';
        if (reg.isNotEmpty) regLabel = reg;
      }

      setState(() {
        _jobId = data['job_number']?.toString() ?? 'REP-$id';
        _customerName = data['customer_name']?.toString() ?? _customerName;
        _vehicle = vehicleLabel;
        _registrationNumber = regLabel;
        _serviceName = data['service_name']?.toString() ?? _serviceName;
        _description = data['customer_concern']?.toString().isNotEmpty == true
            ? data['customer_concern'].toString()
            : _description;
        _bookingDate = data['created_at']?.toString() ?? _bookingDate;
        _workshopName = data['branch_name']?.toString() ?? _workshopName;
        _status = data['status']?.toString() ?? _status;
        _tasks = tasks;
        _inspections = inspections;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load repair job details: $error';
      });
    }
  }

  String _statusLabel(String status) {
    switch (status.toUpperCase()) {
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
      default:
        return status;
    }
  }

  Color _statusColor(String status) {
    final normalized = status.toUpperCase();
    if (normalized == 'COMPLETED') return Colors.green;
    if (normalized == 'IN_PROGRESS' ||
        normalized == 'INSPECTION' ||
        normalized == 'AWAITING_CUSTOMER_APPROVAL' ||
        normalized == 'AWAITING_PARTS') {
      return Colors.orange;
    }
    if (normalized == 'QUALITY_CHECK') return _primaryBlue;
    if (normalized == 'CANCELLED') return Colors.red;
    return Colors.blueGrey;
  }

  Future<Map<String, dynamic>?> _promptCompletionDetails() async {
    final mileageController = TextEditingController();
    final noteController = TextEditingController();
    final oilTypeController = TextEditingController();
    final nextKmController = TextEditingController();
    final nextDateController = TextEditingController();
    final formKey = GlobalKey<FormState>();
    bool oilChanged = false;

    final result = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (dialogContext) {
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Complete Repair Job'),
              content: Form(
                key: formKey,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      TextFormField(
                        controller: mileageController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Current Service Mileage (km, optional)',
                          hintText: 'e.g. 50500',
                        ),
                        validator: (v) {
                          final raw = v?.trim() ?? '';
                          if (raw.isEmpty) return null;
                          final parsed = int.tryParse(raw);
                          if (parsed == null || parsed < 0) {
                            return 'Enter a valid non-negative mileage';
                          }
                          return null;
                        },
                      ),
                      const SizedBox(height: 10),
                      CheckboxListTile(
                        contentPadding: EdgeInsets.zero,
                        title: const Text('Oil changed during this service'),
                        value: oilChanged,
                        onChanged: (v) =>
                            setDialogState(() => oilChanged = v ?? false),
                      ),
                      if (oilChanged) ...[
                        TextFormField(
                          controller: oilTypeController,
                          decoration: const InputDecoration(
                            labelText: 'Oil Type (optional)',
                            hintText: 'e.g. 5W-30 Full Synthetic',
                          ),
                        ),
                        TextFormField(
                          controller: nextKmController,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                            labelText: 'Next Oil Change Mileage (km, optional)',
                          ),
                        ),
                        TextFormField(
                          controller: nextDateController,
                          decoration: const InputDecoration(
                            labelText:
                                'Next Oil Change Date (YYYY-MM-DD, optional)',
                          ),
                        ),
                      ],
                      const SizedBox(height: 10),
                      TextFormField(
                        controller: noteController,
                        decoration: const InputDecoration(
                          labelText: 'Completion Note (optional)',
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(dialogContext),
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: () {
                    if (!formKey.currentState!.validate()) return;
                    final rawKm = mileageController.text.trim();
                    final rawNextKm = nextKmController.text.trim();
                    Navigator.pop(dialogContext, {
                      'mileage': rawKm.isEmpty ? null : int.parse(rawKm),
                      'note': noteController.text.trim(),
                      'oil_changed': oilChanged,
                      'oil_type': oilTypeController.text.trim(),
                      'next_service_mileage_km': rawNextKm.isEmpty
                          ? null
                          : int.tryParse(rawNextKm),
                      'next_service_date': nextDateController.text.trim(),
                    });
                  },
                  child: const Text('Confirm Complete'),
                ),
              ],
            );
          },
        );
      },
    );

    mileageController.dispose();
    noteController.dispose();
    oilTypeController.dispose();
    nextKmController.dispose();
    nextDateController.dispose();
    return result;
  }

  Future<void> _updateStatus(String newStatus) async {
    if (newStatus.toUpperCase() == _status.toUpperCase() || _isUpdating) {
      return;
    }

    int? mileage;
    String note = '';
    bool? oilChanged;
    String? oilType;
    int? nextServiceMileageKm;
    String? nextServiceDate;
    if (newStatus.toUpperCase() == 'COMPLETED') {
      final details = await _promptCompletionDetails();
      if (details == null || !mounted) return;
      mileage = details['mileage'] as int?;
      note = (details['note'] as String?) ?? '';
      oilChanged = details['oil_changed'] as bool?;
      oilType = details['oil_type'] as String?;
      nextServiceMileageKm = details['next_service_mileage_km'] as int?;
      nextServiceDate = details['next_service_date'] as String?;
    }

    if (widget.repairId == null) {
      setState(() => _status = newStatus);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            mileage != null
                ? 'Status updated to ${_statusLabel(newStatus)} ($mileage km).'
                : 'Status updated to ${_statusLabel(newStatus)}.',
          ),
        ),
      );
      return;
    }

    setState(() => _isUpdating = true);
    try {
      await RepairService.updateRepairStatus(
        repairId: widget.repairId!,
        status: newStatus,
        note: note,
        serviceMileageKm: mileage,
        oilChanged: oilChanged,
        oilType: oilType,
        nextServiceMileageKm: nextServiceMileageKm,
        nextServiceDate: nextServiceDate,
      );
      if (!mounted) return;
      setState(() {
        _status = newStatus;
        _isUpdating = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Job status updated to ${_statusLabel(newStatus)}.'),
        ),
      );
    } catch (error) {
      if (!mounted) return;
      setState(() => _isUpdating = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed to update status: $error')),
      );
    }
  }

  Widget _sectionCard({
    required String title,
    required IconData icon,
    required List<Widget> children,
  }) {
    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 16),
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
              children: [
                Icon(icon, color: _primaryBlue, size: 22),
                const SizedBox(width: 10),
                Text(
                  title,
                  style: const TextStyle(
                    color: _navyColor,
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            ...children,
          ],
        ),
      ),
    );
  }

  Widget _detailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Text(
              label,
              style: const TextStyle(fontSize: 13, color: Colors.blueGrey),
            ),
          ),
          const SizedBox(width: 12),
          Flexible(
            child: Text(
              value,
              textAlign: TextAlign.right,
              style: const TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: _navyColor,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStatusCard() {
    final color = _statusColor(_status);

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          Icon(Icons.assignment_turned_in_outlined, color: color, size: 30),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Current Job Status',
                  style: TextStyle(color: Colors.blueGrey, fontSize: 12),
                ),
                const SizedBox(height: 5),
                Text(
                  _statusLabel(_status),
                  style: TextStyle(
                    color: color,
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildStatusActions() {
    return _sectionCard(
      title: 'Job Actions',
      icon: Icons.engineering_outlined,
      children: [
        const Text(
          'Select an action to update the repair job status.',
          style: TextStyle(fontSize: 13, color: Colors.blueGrey),
        ),
        const SizedBox(height: 14),
        ..._availableStatuses.map((status) {
          final isCurrent = _status.toUpperCase() == status;
          final label = _statusLabel(status);

          return Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: SizedBox(
              width: double.infinity,
              height: 46,
              child: OutlinedButton(
                onPressed: isCurrent || _isUpdating
                    ? null
                    : () => _updateStatus(status),
                style: OutlinedButton.styleFrom(
                  foregroundColor: _primaryBlue,
                  side: BorderSide(
                    color: isCurrent ? Colors.green : _primaryBlue,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    if (isCurrent) ...[
                      const Icon(
                        Icons.check_circle,
                        size: 18,
                        color: Colors.green,
                      ),
                      const SizedBox(width: 8),
                    ],
                    Text(
                      isCurrent ? '$label (Current)' : label,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                  ],
                ),
              ),
            ),
          );
        }),
      ],
    );
  }

  Future<void> _toggleTaskComplete(Map<String, dynamic> task) async {
    final repairId = widget.repairId;
    final taskId = int.tryParse(task['id']?.toString() ?? '');
    if (repairId == null || taskId == null) return;

    final currentStatus = (task['status']?.toString() ?? 'PENDING')
        .toUpperCase();
    final nextStatus = currentStatus == 'COMPLETED'
        ? 'IN_PROGRESS'
        : 'COMPLETED';

    try {
      await RepairService.updateTask(
        repairId: repairId,
        taskId: taskId,
        data: {'status': nextStatus},
      );
      if (!mounted) return;
      setState(() => task['status'] = nextStatus);
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Task updated to $nextStatus.')));
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Unable to update task: $error')));
    }
  }

  Future<void> _openCreateInspectionDialog() async {
    final repairId = widget.repairId;
    if (repairId == null) return;

    final created = await showDialog<bool>(
      context: context,
      builder: (_) => _CreateInspectionDialog(repairId: repairId),
    );
    if (created == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Inspection & estimate submitted for customer approval.',
          ),
        ),
      );
      await _loadRepairJob();
    }
  }

  Future<void> _openCreateTaskDialog() async {
    final repairId = widget.repairId;
    if (repairId == null) return;

    final created = await showDialog<bool>(
      context: context,
      builder: (_) => _CreateTaskDialog(repairId: repairId),
    );
    if (created == true && mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Repair task added.')));
      await _loadRepairJob();
    }
  }

  Widget _buildInspectionsSection() {
    return _sectionCard(
      title: 'Inspections & Estimates',
      icon: Icons.fact_check_outlined,
      children: [
        if (_inspections.isEmpty)
          const Text(
            'No inspections submitted yet.',
            style: TextStyle(color: Colors.blueGrey, fontSize: 13),
          )
        else
          ..._inspections.map((insp) {
            final findings = insp['findings']?.toString() ?? '';
            final recommended = insp['recommended_work']?.toString() ?? '';
            final cost = insp['estimated_cost']?.toString() ?? '';
            return Container(
              width: double.infinity,
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: const Color(0xFFF5F7FB),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    findings.isNotEmpty ? findings : 'Inspection Report',
                    style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      color: _navyColor,
                    ),
                  ),
                  if (recommended.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text(
                      'Recommended: $recommended',
                      style: const TextStyle(
                        fontSize: 12,
                        color: Colors.blueGrey,
                      ),
                    ),
                  ],
                  if (cost.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text(
                      'Estimated Cost: PKR $cost',
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.bold,
                        color: _primaryBlue,
                      ),
                    ),
                  ],
                ],
              ),
            );
          }),
        if (widget.repairId != null) ...[
          const SizedBox(height: 8),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: _openCreateInspectionDialog,
              icon: const Icon(Icons.add_chart_rounded, size: 18),
              label: const Text('Submit Inspection / Estimate'),
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildTasksSection() {
    if (_tasks.isEmpty && widget.repairId == null) {
      return const SizedBox.shrink();
    }

    return _sectionCard(
      title: 'Repair Tasks',
      icon: Icons.checklist_rounded,
      children: [
        if (_tasks.isEmpty)
          const Text(
            'No tasks added yet.',
            style: TextStyle(color: Colors.blueGrey, fontSize: 13),
          )
        else
          ..._tasks.map((task) {
            final title = task['title']?.toString() ?? 'Task';
            final status = (task['status']?.toString() ?? 'PENDING')
                .toUpperCase();
            final done = status == 'COMPLETED';
            return Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      title,
                      style: TextStyle(
                        color: _navyColor,
                        decoration: done ? TextDecoration.lineThrough : null,
                      ),
                    ),
                  ),
                  TextButton(
                    onPressed: () => _toggleTaskComplete(task),
                    child: Text(done ? 'Completed' : 'Mark Done'),
                  ),
                ],
              ),
            );
          }),
        if (widget.repairId != null) ...[
          const SizedBox(height: 8),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: _openCreateTaskDialog,
              icon: const Icon(Icons.add_task_rounded, size: 18),
              label: const Text('Add Repair Task'),
            ),
          ),
        ],
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _backgroundColor,
      appBar: AppBar(
        title: const Text(
          'Job Details',
          style: TextStyle(color: _navyColor, fontWeight: FontWeight.bold),
        ),
        backgroundColor: Colors.white,
        foregroundColor: _navyColor,
        elevation: 0,
        actions: [
          if (widget.repairId != null)
            IconButton(
              tooltip: 'Refresh job',
              icon: const Icon(Icons.refresh_rounded),
              onPressed: _loadRepairJob,
            ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : SafeArea(
              child: ListView(
                padding: const EdgeInsets.all(18),
                children: [
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(
                        _error!,
                        style: const TextStyle(color: Colors.red),
                      ),
                    ),
                  const Text(
                    'Assigned Job',
                    style: TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.bold,
                      color: _navyColor,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Job ID: $_jobId',
                    style: const TextStyle(
                      fontSize: 13,
                      color: Colors.blueGrey,
                    ),
                  ),
                  const SizedBox(height: 18),
                  _buildStatusCard(),
                  const SizedBox(height: 20),
                  _sectionCard(
                    title: 'Customer Information',
                    icon: Icons.person_outline,
                    children: [_detailRow('Customer Name', _customerName)],
                  ),
                  _sectionCard(
                    title: 'Vehicle Information',
                    icon: Icons.directions_car_outlined,
                    children: [
                      _detailRow('Vehicle', _vehicle),
                      _detailRow('Registration Number', _registrationNumber),
                    ],
                  ),
                  _sectionCard(
                    title: 'Service Requirements',
                    icon: Icons.build_outlined,
                    children: [
                      _detailRow('Service', _serviceName),
                      const SizedBox(height: 4),
                      const Text(
                        'Description',
                        style: TextStyle(
                          fontSize: 13,
                          color: Colors.blueGrey,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        _description,
                        style: const TextStyle(
                          fontSize: 14,
                          color: _navyColor,
                          height: 1.5,
                        ),
                      ),
                    ],
                  ),
                  _sectionCard(
                    title: 'Booking Information',
                    icon: Icons.calendar_month_outlined,
                    children: [
                      _detailRow('Booking Date', _bookingDate),
                      _detailRow('Workshop', _workshopName),
                    ],
                  ),
                  _buildInspectionsSection(),
                  _buildTasksSection(),
                  _buildStatusActions(),
                  const SizedBox(height: 20),
                ],
              ),
            ),
    );
  }
}

class _CreateInspectionDialog extends StatefulWidget {
  const _CreateInspectionDialog({required this.repairId});

  final int repairId;

  @override
  State<_CreateInspectionDialog> createState() =>
      _CreateInspectionDialogState();
}

class _CreateInspectionDialogState extends State<_CreateInspectionDialog> {
  final _formKey = GlobalKey<FormState>();
  final _findingsController = TextEditingController();
  final _recommendedController = TextEditingController();
  final _costController = TextEditingController();
  bool _isSubmitting = false;

  @override
  void dispose() {
    _findingsController.dispose();
    _recommendedController.dispose();
    _costController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _isSubmitting = true);
    try {
      final rawCost = _costController.text.trim();
      await RepairService.createInspection(
        repairId: widget.repairId,
        findings: _findingsController.text.trim(),
        recommendedWork: _recommendedController.text.trim(),
        estimatedCost: rawCost.isEmpty ? null : num.parse(rawCost),
      );
      if (!mounted) return;
      Navigator.pop(context, true);
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to submit inspection: $error')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Submit Inspection / Estimate'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _findingsController,
                maxLines: 3,
                decoration: const InputDecoration(
                  labelText: 'Inspection Findings *',
                ),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _recommendedController,
                maxLines: 2,
                decoration: const InputDecoration(
                  labelText: 'Recommended Work',
                ),
              ),
              TextFormField(
                controller: _costController,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(
                  labelText: 'Estimated Cost (PKR)',
                ),
                validator: (v) {
                  final raw = v?.trim() ?? '';
                  if (raw.isEmpty) return null;
                  final parsed = num.tryParse(raw);
                  return (parsed == null || parsed < 0)
                      ? 'Enter a valid amount'
                      : null;
                },
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          child: Text(_isSubmitting ? 'Submitting...' : 'Submit'),
        ),
      ],
    );
  }
}

class _CreateTaskDialog extends StatefulWidget {
  const _CreateTaskDialog({required this.repairId});

  final int repairId;

  @override
  State<_CreateTaskDialog> createState() => _CreateTaskDialogState();
}

class _CreateTaskDialogState extends State<_CreateTaskDialog> {
  final _formKey = GlobalKey<FormState>();
  final _titleController = TextEditingController();
  final _descController = TextEditingController();
  final _minutesController = TextEditingController();
  bool _isSubmitting = false;

  @override
  void dispose() {
    _titleController.dispose();
    _descController.dispose();
    _minutesController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _isSubmitting = true);
    try {
      final rawMinutes = _minutesController.text.trim();
      await RepairService.createTask(
        repairId: widget.repairId,
        title: _titleController.text.trim(),
        description: _descController.text.trim(),
        estimatedMinutes: rawMinutes.isEmpty ? null : int.parse(rawMinutes),
      );
      if (!mounted) return;
      Navigator.pop(context, true);
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Unable to add task: $error')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Add Repair Task'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _titleController,
                decoration: const InputDecoration(labelText: 'Task Title *'),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _descController,
                maxLines: 2,
                decoration: const InputDecoration(
                  labelText: 'Description (optional)',
                ),
              ),
              TextFormField(
                controller: _minutesController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Estimated Minutes (optional)',
                ),
                validator: (v) {
                  final raw = v?.trim() ?? '';
                  if (raw.isEmpty) return null;
                  final parsed = int.tryParse(raw);
                  return (parsed == null || parsed <= 0)
                      ? 'Enter a positive number'
                      : null;
                },
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          child: Text(_isSubmitting ? 'Adding...' : 'Add Task'),
        ),
      ],
    );
  }
}
