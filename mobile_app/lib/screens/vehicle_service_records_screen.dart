import 'package:material_ui/material_ui.dart';

import '../services/customer_service.dart';

const Color _srBlue = Color(0xFF1565C0);
const Color _srNavy = Color(0xFF102A43);
const Color _srBg = Color(0xFFF5F7FB);

class VehicleServiceRecordsScreen extends StatefulWidget {
  const VehicleServiceRecordsScreen({
    super.key,
    required this.vehicleId,
    required this.vehicleLabel,
    this.initialRecords,
  });

  final int vehicleId;
  final String vehicleLabel;
  final List<Map<String, dynamic>>? initialRecords;

  @override
  State<VehicleServiceRecordsScreen> createState() =>
      _VehicleServiceRecordsScreenState();
}

class _VehicleServiceRecordsScreenState
    extends State<VehicleServiceRecordsScreen> {
  List<Map<String, dynamic>> _records = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialRecords != null) {
      _records = widget.initialRecords!
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
      _isLoading = false;
    } else {
      _loadRecords();
    }
  }

  Future<void> _loadRecords() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final list = await CustomerService.getVehicleServiceRecords(
        widget.vehicleId,
      );
      if (!mounted) return;
      setState(() {
        _records = list;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load service records: $error';
      });
    }
  }

  Future<void> _openCreateDialog() async {
    final created = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (_) => _CreateServiceRecordDialog(
        vehicleId: widget.vehicleId,
        isPreviewMode: widget.initialRecords != null,
      ),
    );
    if (created == null || !mounted) return;

    if (widget.initialRecords != null) {
      setState(() => _records.insert(0, created));
    } else {
      await _loadRecords();
    }
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Oil change / service record saved successfully.'),
        ),
      );
    }
  }

  Future<void> _deleteRecord(Map<String, dynamic> record) async {
    final id = int.tryParse(record['id']?.toString() ?? '');
    if (id == null) return;
    if (widget.initialRecords != null) {
      setState(() => _records.remove(record));
      return;
    }
    try {
      await CustomerService.deleteServiceRecord(id);
      if (mounted) await _loadRecords();
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to delete record: $error')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _srBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _srNavy,
        elevation: 0,
        title: Text(
          'Oil Change & Service Records',
          style: const TextStyle(color: _srNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: _srBlue),
            onPressed: _loadRecords,
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openCreateDialog,
        backgroundColor: _srBlue,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.oil_barrel_outlined),
        label: const Text('Log Service Record'),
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
                      onPressed: _loadRecords,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : RefreshIndicator(
              onRefresh: _loadRecords,
              child: _records.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: [
                        const SizedBox(height: 48),
                        const Icon(
                          Icons.oil_barrel_outlined,
                          size: 60,
                          color: _srBlue,
                        ),
                        const SizedBox(height: 12),
                        Text(
                          'No service records for ${widget.vehicleLabel} yet.',
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _srNavy,
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Log oil changes, service mileage (km), and next due targets to keep maintenance reminders up to date.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(16),
                      itemCount: _records.length,
                      itemBuilder: (context, index) {
                        final rec = _records[index];
                        final type =
                            (rec['service_type']?.toString() ?? 'OIL_CHANGE')
                                .replaceAll('_', ' ');
                        final date = rec['service_date']?.toString() ?? '';
                        final km = rec['service_mileage_km']?.toString() ?? '0';
                        final nextKm =
                            rec['next_service_mileage_km']?.toString() ?? '';
                        final nextDate =
                            rec['next_service_date']?.toString() ?? '';
                        final oilType = rec['oil_type']?.toString() ?? '';
                        final notes = rec['notes']?.toString() ?? '';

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
                                        type,
                                        style: const TextStyle(
                                          fontWeight: FontWeight.bold,
                                          fontSize: 15,
                                          color: _srNavy,
                                        ),
                                      ),
                                    ),
                                    Text(
                                      date,
                                      style: const TextStyle(
                                        fontSize: 12,
                                        color: Colors.blueGrey,
                                      ),
                                    ),
                                    IconButton(
                                      tooltip: 'Delete record',
                                      icon: const Icon(
                                        Icons.delete_outline,
                                        size: 18,
                                        color: Colors.red,
                                      ),
                                      onPressed: () => _deleteRecord(rec),
                                    ),
                                  ],
                                ),
                                Text(
                                  'Service Mileage: $km km',
                                  style: const TextStyle(
                                    color: _srBlue,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                                if (oilType.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    'Oil Type: $oilType',
                                    style: const TextStyle(fontSize: 13),
                                  ),
                                ],
                                if (nextKm.isNotEmpty ||
                                    nextDate.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    'Next Due: ${[if (nextKm.isNotEmpty) '$nextKm km', if (nextDate.isNotEmpty) nextDate].join(' • ')}',
                                    style: const TextStyle(
                                      fontSize: 12,
                                      color: Colors.blueGrey,
                                    ),
                                  ),
                                ],
                                if (notes.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    notes,
                                    style: const TextStyle(
                                      fontSize: 12,
                                      color: Colors.blueGrey,
                                    ),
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

class _CreateServiceRecordDialog extends StatefulWidget {
  const _CreateServiceRecordDialog({
    required this.vehicleId,
    required this.isPreviewMode,
  });

  final int vehicleId;
  final bool isPreviewMode;

  @override
  State<_CreateServiceRecordDialog> createState() =>
      _CreateServiceRecordDialogState();
}

class _CreateServiceRecordDialogState
    extends State<_CreateServiceRecordDialog> {
  final _formKey = GlobalKey<FormState>();
  String _serviceType = 'OIL_CHANGE';
  late final TextEditingController _dateController;
  final _mileageController = TextEditingController();
  final _nextMileageController = TextEditingController();
  final _nextDateController = TextEditingController();
  final _oilTypeController = TextEditingController();
  final _notesController = TextEditingController();
  bool _autoReminder = true;
  bool _isSubmitting = false;

  static const _serviceTypes = [
    'OIL_CHANGE',
    'GENERAL_SERVICE',
    'BRAKE_SERVICE',
    'TIRE_ROTATION',
    'INSPECTION',
    'OTHER',
  ];

  @override
  void initState() {
    super.initState();
    final now = DateTime.now();
    _dateController = TextEditingController(
      text:
          '${now.year}-${now.month.toString().padLeft(2, '0')}-${now.day.toString().padLeft(2, '0')}',
    );
  }

  @override
  void dispose() {
    _dateController.dispose();
    _mileageController.dispose();
    _nextMileageController.dispose();
    _nextDateController.dispose();
    _oilTypeController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final km = int.parse(_mileageController.text.trim());
    final rawNextKm = _nextMileageController.text.trim();
    final nextKm = rawNextKm.isEmpty ? null : int.parse(rawNextKm);
    final nextDate = _nextDateController.text.trim();

    final payload = <String, dynamic>{
      'service_type': _serviceType,
      'service_date': _dateController.text.trim(),
      'service_mileage_km': km,
      'next_service_mileage_km': ?nextKm,
      if (nextDate.isNotEmpty) 'next_service_date': nextDate,
      if (_oilTypeController.text.trim().isNotEmpty)
        'oil_type': _oilTypeController.text.trim(),
      'notes': _notesController.text.trim(),
      'auto_create_reminder': _autoReminder,
    };

    if (widget.isPreviewMode) {
      Navigator.pop(context, {'id': 999, ...payload});
      return;
    }

    setState(() => _isSubmitting = true);
    try {
      final created = await CustomerService.createVehicleServiceRecord(
        widget.vehicleId,
        payload,
      );
      if (mounted) Navigator.pop(context, created);
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Could not save service record: $error')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Log Oil Change / Service'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                initialValue: _serviceType,
                decoration: const InputDecoration(labelText: 'Service Type'),
                items: _serviceTypes
                    .map(
                      (t) => DropdownMenuItem(
                        value: t,
                        child: Text(t.replaceAll('_', ' ')),
                      ),
                    )
                    .toList(),
                onChanged: (v) {
                  if (v != null) setState(() => _serviceType = v);
                },
              ),
              TextFormField(
                controller: _dateController,
                decoration: const InputDecoration(
                  labelText: 'Service Date (YYYY-MM-DD) *',
                ),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _mileageController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Current Service Mileage (km) *',
                ),
                validator: (v) {
                  final n = int.tryParse(v?.trim() ?? '');
                  return (n == null || n < 0) ? 'Enter valid km' : null;
                },
              ),
              TextFormField(
                controller: _oilTypeController,
                decoration: const InputDecoration(
                  labelText: 'Oil Type (e.g. 5W-30 Full Synthetic)',
                ),
              ),
              TextFormField(
                controller: _nextMileageController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Next Service Mileage (km, optional)',
                ),
                validator: (v) {
                  final raw = v?.trim() ?? '';
                  if (raw.isEmpty) return null;
                  final next = int.tryParse(raw);
                  final current = int.tryParse(_mileageController.text.trim());
                  if (next == null || (current != null && next <= current)) {
                    return 'Must be greater than service mileage';
                  }
                  return null;
                },
              ),
              TextFormField(
                controller: _nextDateController,
                decoration: const InputDecoration(
                  labelText: 'Next Service Date (YYYY-MM-DD, optional)',
                ),
              ),
              TextFormField(
                controller: _notesController,
                maxLines: 2,
                decoration: const InputDecoration(
                  labelText: 'Notes (optional)',
                ),
              ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text(
                  'Auto-create maintenance reminder',
                  style: TextStyle(fontSize: 13),
                ),
                value: _autoReminder,
                onChanged: (v) => setState(() => _autoReminder = v),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          child: Text(_isSubmitting ? 'Saving...' : 'Save'),
        ),
      ],
    );
  }
}
