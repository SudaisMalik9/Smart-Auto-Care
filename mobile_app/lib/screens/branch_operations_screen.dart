import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/repair_service.dart';
import '../services/workshop_service.dart';
import '../widgets/booking_actions_helper.dart';
import 'mechanic_job_details_screen.dart';

const Color _opsBlue = Color(0xFF1565C0);
const Color _opsNavy = Color(0xFF102A43);
const Color _opsBg = Color(0xFFF5F7FB);

class BranchBookingsScreen extends StatefulWidget {
  const BranchBookingsScreen({
    super.key,
    required this.branchId,
    required this.branchName,
    this.initialBookings,
  });

  final int branchId;
  final String branchName;
  final List<Map<String, dynamic>>? initialBookings;

  @override
  State<BranchBookingsScreen> createState() => _BranchBookingsScreenState();
}

class _BranchBookingsScreenState extends State<BranchBookingsScreen> {
  List<Map<String, dynamic>> _bookings = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialBookings != null) {
      _bookings = widget.initialBookings!
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      _isLoading = false;
    } else {
      _load();
    }
  }

  Future<void> _load() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final list = await AppointmentService.getAppointments(
        branchId: widget.branchId,
      );
      if (!mounted) return;
      setState(() {
        _bookings = list;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load bookings: $error';
      });
    }
  }

  Future<void> _createRepairJob(Map<String, dynamic> appointment) async {
    final apptId = int.tryParse(appointment['id']?.toString() ?? '');
    if (apptId == null) return;
    try {
      await RepairService.createRepairJob(
        appointmentId: apptId,
        customerConcern: appointment['customer_notes']?.toString() ?? '',
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Repair job created successfully.')),
      );
      await _load();
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to create repair job: $error')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _opsBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _opsNavy,
        elevation: 0,
        title: Text(
          '${widget.branchName} Bookings',
          style: const TextStyle(color: _opsNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: _opsBlue),
            onPressed: _load,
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
                    Text(_error!, textAlign: TextAlign.center),
                    const SizedBox(height: 12),
                    ElevatedButton(
                      onPressed: _load,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : _bookings.isEmpty
          ? const Center(child: Text('No bookings found for this branch.'))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView.builder(
                padding: const EdgeInsets.all(16),
                itemCount: _bookings.length,
                itemBuilder: (context, index) {
                  final appt = _bookings[index];
                  final apptId = int.tryParse(appt['id']?.toString() ?? '');
                  final rawStatus = (appt['status']?.toString() ?? '')
                      .toUpperCase();
                  final customer =
                      appt['customer_name']?.toString() ?? 'Customer';
                  final service = appt['service_name']?.toString() ?? 'Service';
                  final date =
                      appt['scheduled_datetime']?.toString() ??
                      appt['preferred_datetime']?.toString() ??
                      '';

                  return Card(
                    color: Colors.white,
                    elevation: 0,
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
                            children: [
                              Expanded(
                                child: Text(
                                  customer,
                                  style: const TextStyle(
                                    fontWeight: FontWeight.bold,
                                    fontSize: 15,
                                    color: _opsNavy,
                                  ),
                                ),
                              ),
                              Text(
                                rawStatus,
                                style: const TextStyle(
                                  color: _opsBlue,
                                  fontWeight: FontWeight.bold,
                                  fontSize: 12,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 4),
                          Text(
                            service,
                            style: const TextStyle(color: Colors.blueGrey),
                          ),
                          if (date.isNotEmpty) ...[
                            const SizedBox(height: 4),
                            Text(
                              date,
                              style: const TextStyle(
                                fontSize: 12,
                                color: Colors.blueGrey,
                              ),
                            ),
                          ],
                          if (apptId != null) ...[
                            const SizedBox(height: 12),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                if (rawStatus == 'PENDING' ||
                                    rawStatus == 'ALTERNATIVE_PROPOSED' ||
                                    rawStatus ==
                                        'CUSTOMER_RESPONSE_REQUIRED') ...[
                                  ElevatedButton(
                                    onPressed: () async {
                                      final ok =
                                          await BookingActionsHelper.confirmBooking(
                                            context,
                                            apptId,
                                          );
                                      if (ok && mounted) await _load();
                                    },
                                    style: ElevatedButton.styleFrom(
                                      backgroundColor: Colors.green,
                                      foregroundColor: Colors.white,
                                    ),
                                    child: const Text('Confirm'),
                                  ),
                                  OutlinedButton(
                                    onPressed: () async {
                                      final ok =
                                          await BookingActionsHelper.proposeAlternative(
                                            context,
                                            apptId,
                                          );
                                      if (ok && mounted) await _load();
                                    },
                                    child: const Text('Reschedule'),
                                  ),
                                  OutlinedButton(
                                    onPressed: () async {
                                      final ok =
                                          await BookingActionsHelper.rejectBooking(
                                            context,
                                            apptId,
                                          );
                                      if (ok && mounted) await _load();
                                    },
                                    style: OutlinedButton.styleFrom(
                                      foregroundColor: Colors.red,
                                    ),
                                    child: const Text('Reject'),
                                  ),
                                ],
                                if (rawStatus == 'CONFIRMED' ||
                                    rawStatus == 'IN_PROGRESS') ...[
                                  OutlinedButton(
                                    onPressed: () async {
                                      final ok =
                                          await BookingActionsHelper.assignMechanic(
                                            context,
                                            appointmentId: apptId,
                                            branchId: widget.branchId,
                                          );
                                      if (ok && mounted) await _load();
                                    },
                                    child: const Text('Assign Mechanic'),
                                  ),
                                  OutlinedButton(
                                    onPressed: () => _createRepairJob(appt),
                                    child: const Text('Create Job'),
                                  ),
                                ],
                                if (rawStatus != 'COMPLETED' &&
                                    rawStatus != 'CANCELLED' &&
                                    rawStatus != 'REJECTED')
                                  TextButton(
                                    onPressed: () async {
                                      final ok =
                                          await BookingActionsHelper.cancelBooking(
                                            context,
                                            apptId,
                                          );
                                      if (ok && mounted) await _load();
                                    },
                                    style: TextButton.styleFrom(
                                      foregroundColor: Colors.red,
                                    ),
                                    child: const Text('Cancel'),
                                  ),
                              ],
                            ),
                          ],
                        ],
                      ),
                    ),
                  );
                },
              ),
            ),
    );
  }
}

class BranchRepairsScreen extends StatefulWidget {
  const BranchRepairsScreen({
    super.key,
    required this.branchId,
    required this.branchName,
    this.initialRepairs,
  });

  final int branchId;
  final String branchName;
  final List<Map<String, dynamic>>? initialRepairs;

  @override
  State<BranchRepairsScreen> createState() => _BranchRepairsScreenState();
}

class _BranchRepairsScreenState extends State<BranchRepairsScreen> {
  List<Map<String, dynamic>> _repairs = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialRepairs != null) {
      _repairs = widget.initialRepairs!
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      _isLoading = false;
    } else {
      _load();
    }
  }

  Future<void> _load() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final list = await RepairService.getRepairJobs(branchId: widget.branchId);
      if (!mounted) return;
      setState(() {
        _repairs = list;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load repair jobs: $error';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _opsBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _opsNavy,
        elevation: 0,
        title: Text(
          '${widget.branchName} Repair Jobs',
          style: const TextStyle(color: _opsNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: _opsBlue),
            onPressed: _load,
          ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? Center(child: Text(_error!, textAlign: TextAlign.center))
          : _repairs.isEmpty
          ? const Center(child: Text('No repair jobs found for this branch.'))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView.builder(
                padding: const EdgeInsets.all(16),
                itemCount: _repairs.length,
                itemBuilder: (context, index) {
                  final job = _repairs[index];
                  final id = int.tryParse(job['id']?.toString() ?? '');
                  final jobNumber =
                      job['job_number']?.toString() ?? 'Job #${job['id']}';
                  final vehicle = job['vehicle_name']?.toString() ?? 'Vehicle';
                  final status =
                      job['status']?.toString() ?? 'VEHICLE_RECEIVED';

                  return Card(
                    color: Colors.white,
                    elevation: 0,
                    margin: const EdgeInsets.only(bottom: 12),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                      side: const BorderSide(color: Color(0xFFE3EAF3)),
                    ),
                    child: ListTile(
                      title: Text(
                        '$jobNumber — $vehicle',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          color: _opsNavy,
                        ),
                      ),
                      subtitle: Text(
                        '${job['customer_name'] ?? 'Customer'} • $status',
                      ),
                      trailing: const Icon(Icons.chevron_right_rounded),
                      onTap: () {
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => MechanicJobDetailsScreen(
                              repairId: id,
                              jobId: jobNumber,
                              customerName: job['customer_name']?.toString(),
                              vehicle: vehicle,
                              registrationNumber: job['registration_number']
                                  ?.toString(),
                              workshopName: widget.branchName,
                              description: job['customer_concern']?.toString(),
                              status: status,
                            ),
                          ),
                        ).then((_) {
                          if (mounted && widget.initialRepairs == null) _load();
                        });
                      },
                    ),
                  );
                },
              ),
            ),
    );
  }
}

class BranchServicesDepartmentsScreen extends StatefulWidget {
  const BranchServicesDepartmentsScreen({
    super.key,
    required this.branchId,
    required this.branchName,
    this.initialServices,
    this.initialDepartments,
  });

  final int branchId;
  final String branchName;
  final List<Map<String, dynamic>>? initialServices;
  final List<Map<String, dynamic>>? initialDepartments;

  @override
  State<BranchServicesDepartmentsScreen> createState() =>
      _BranchServicesDepartmentsScreenState();
}

class _BranchServicesDepartmentsScreenState
    extends State<BranchServicesDepartmentsScreen> {
  List<Map<String, dynamic>> _services = [];
  List<Map<String, dynamic>> _departments = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialServices != null || widget.initialDepartments != null) {
      _services = (widget.initialServices ?? const [])
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      _departments = (widget.initialDepartments ?? const [])
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      _isLoading = false;
    } else {
      _load();
    }
  }

  Future<void> _load() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final results = await Future.wait([
        WorkshopService.getServices(widget.branchId),
        WorkshopService.getDepartments(widget.branchId),
      ]);
      if (!mounted) return;
      setState(() {
        _services = results[0];
        _departments = results[1];
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load branch services & departments: $error';
      });
    }
  }

  Future<void> _addDepartment() async {
    final created = await showDialog<bool>(
      context: context,
      builder: (_) => _CreateDepartmentDialog(branchId: widget.branchId),
    );
    if (created == true && mounted) await _load();
  }

  Future<void> _addService() async {
    final created = await showDialog<bool>(
      context: context,
      builder: (_) => _CreateServiceDialog(
        branchId: widget.branchId,
        departments: _departments,
      ),
    );
    if (created == true && mounted) await _load();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _opsBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _opsNavy,
        elevation: 0,
        title: Text(
          'Services & Departments',
          style: const TextStyle(color: _opsNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: _opsBlue),
            onPressed: _load,
          ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? Center(child: Text(_error!, textAlign: TextAlign.center))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Departments',
                        style: TextStyle(
                          fontSize: 17,
                          fontWeight: FontWeight.bold,
                          color: _opsNavy,
                        ),
                      ),
                      TextButton.icon(
                        onPressed: _addDepartment,
                        icon: const Icon(Icons.add),
                        label: const Text('Add Department'),
                      ),
                    ],
                  ),
                  if (_departments.isEmpty)
                    const Text(
                      'No departments configured yet.',
                      style: TextStyle(color: Colors.blueGrey),
                    )
                  else
                    ..._departments.map((dept) {
                      final id = int.tryParse(dept['id']?.toString() ?? '');
                      return Card(
                        color: Colors.white,
                        elevation: 0,
                        margin: const EdgeInsets.only(bottom: 8),
                        child: ListTile(
                          title: Text(dept['name']?.toString() ?? 'Department'),
                          subtitle: Text(dept['description']?.toString() ?? ''),
                          trailing: id == null
                              ? null
                              : IconButton(
                                  icon: const Icon(
                                    Icons.delete_outline,
                                    color: Colors.red,
                                  ),
                                  onPressed: () async {
                                    await WorkshopService.deleteDepartment(id);
                                    if (mounted) await _load();
                                  },
                                ),
                        ),
                      );
                    }),
                  const SizedBox(height: 18),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Services',
                        style: TextStyle(
                          fontSize: 17,
                          fontWeight: FontWeight.bold,
                          color: _opsNavy,
                        ),
                      ),
                      TextButton.icon(
                        onPressed: _addService,
                        icon: const Icon(Icons.add),
                        label: const Text('Add Service'),
                      ),
                    ],
                  ),
                  if (_services.isEmpty)
                    const Text(
                      'No services configured yet.',
                      style: TextStyle(color: Colors.blueGrey),
                    )
                  else
                    ..._services.map((svc) {
                      final id = int.tryParse(svc['id']?.toString() ?? '');
                      return Card(
                        color: Colors.white,
                        elevation: 0,
                        margin: const EdgeInsets.only(bottom: 8),
                        child: ListTile(
                          title: Text(svc['name']?.toString() ?? 'Service'),
                          subtitle: Text(
                            'PKR ${svc['price'] ?? '0'} • ${svc['estimated_duration_minutes'] ?? '-'} min',
                          ),
                          trailing: id == null
                              ? null
                              : IconButton(
                                  icon: const Icon(
                                    Icons.delete_outline,
                                    color: Colors.red,
                                  ),
                                  onPressed: () async {
                                    await WorkshopService.deleteService(id);
                                    if (mounted) await _load();
                                  },
                                ),
                        ),
                      );
                    }),
                ],
              ),
            ),
    );
  }
}

class _CreateDepartmentDialog extends StatefulWidget {
  const _CreateDepartmentDialog({required this.branchId});

  final int branchId;

  @override
  State<_CreateDepartmentDialog> createState() =>
      _CreateDepartmentDialogState();
}

class _CreateDepartmentDialogState extends State<_CreateDepartmentDialog> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _descController = TextEditingController();
  bool _submitting = false;

  @override
  void dispose() {
    _nameController.dispose();
    _descController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Add Department'),
      content: Form(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextFormField(
              controller: _nameController,
              decoration: const InputDecoration(labelText: 'Department Name *'),
              validator: (v) =>
                  v == null || v.trim().isEmpty ? 'Required' : null,
            ),
            TextFormField(
              controller: _descController,
              decoration: const InputDecoration(
                labelText: 'Description (optional)',
              ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting
              ? null
              : () async {
                  if (!_formKey.currentState!.validate()) return;
                  setState(() => _submitting = true);
                  try {
                    await WorkshopService.createDepartment(
                      widget.branchId,
                      name: _nameController.text.trim(),
                      description: _descController.text.trim(),
                    );
                    if (context.mounted) Navigator.pop(context, true);
                  } catch (e) {
                    if (context.mounted) {
                      setState(() => _submitting = false);
                      ScaffoldMessenger.of(context)
                          .showSnackBar(SnackBar(content: Text('Failed: $e')));
                    }
                  }
                },
          child: const Text('Create'),
        ),
      ],
    );
  }
}

class _CreateServiceDialog extends StatefulWidget {
  const _CreateServiceDialog({
    required this.branchId,
    required this.departments,
  });

  final int branchId;
  final List<Map<String, dynamic>> departments;

  @override
  State<_CreateServiceDialog> createState() => _CreateServiceDialogState();
}

class _CreateServiceDialogState extends State<_CreateServiceDialog> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _priceController = TextEditingController();
  final _durationController = TextEditingController(text: '45');
  int? _departmentId;
  bool _submitting = false;

  @override
  void dispose() {
    _nameController.dispose();
    _priceController.dispose();
    _durationController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Add Service'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                controller: _nameController,
                decoration: const InputDecoration(labelText: 'Service Name *'),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _priceController,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(labelText: 'Price (PKR) *'),
                validator: (v) {
                  final n = num.tryParse(v?.trim() ?? '');
                  return (n == null || n <= 0) ? 'Must be > 0' : null;
                },
              ),
              TextFormField(
                controller: _durationController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Duration (minutes) *',
                ),
                validator: (v) {
                  final n = int.tryParse(v?.trim() ?? '');
                  return (n == null || n <= 0) ? 'Must be > 0' : null;
                },
              ),
              if (widget.departments.isNotEmpty)
                DropdownButtonFormField<int?>(
                  initialValue: _departmentId,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Department (optional)',
                  ),
                  items: [
                    const DropdownMenuItem<int?>(
                      value: null,
                      child: Text('None'),
                    ),
                    ...widget.departments.map((d) {
                      final id = int.tryParse(d['id']?.toString() ?? '');
                      return DropdownMenuItem<int?>(
                        value: id,
                        child: Text(d['name']?.toString() ?? 'Department'),
                      );
                    }),
                  ],
                  onChanged: (v) => setState(() => _departmentId = v),
                ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting
              ? null
              : () async {
                  if (!_formKey.currentState!.validate()) return;
                  setState(() => _submitting = true);
                  try {
                    await WorkshopService.createService(
                      widget.branchId,
                      name: _nameController.text.trim(),
                      price: num.parse(_priceController.text.trim()),
                      estimatedDurationMinutes: int.parse(
                        _durationController.text.trim(),
                      ),
                      departmentId: _departmentId,
                    );
                    if (context.mounted) Navigator.pop(context, true);
                  } catch (e) {
                    if (context.mounted) {
                      setState(() => _submitting = false);
                      ScaffoldMessenger.of(context)
                          .showSnackBar(SnackBar(content: Text('Failed: $e')));
                    }
                  }
                },
          child: const Text('Create'),
        ),
      ],
    );
  }
}
