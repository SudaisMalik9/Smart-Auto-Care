import 'package:material_ui/material_ui.dart';

import '../services/customer_service.dart';
import '../services/maintenance_reminder_service.dart';

const Color _remBlue = Color(0xFF1565C0);
const Color _remNavy = Color(0xFF102A43);
const Color _remBg = Color(0xFFF5F7FB);

class MaintenanceRemindersScreen extends StatefulWidget {
  const MaintenanceRemindersScreen({
    super.key,
    this.initialReminders,
    this.initialVehicles,
  });

  final List<Map<String, dynamic>>? initialReminders;
  final List<Map<String, dynamic>>? initialVehicles;

  @override
  State<MaintenanceRemindersScreen> createState() =>
      _MaintenanceRemindersScreenState();
}

class _MaintenanceRemindersScreenState
    extends State<MaintenanceRemindersScreen> {
  List<Map<String, dynamic>> _reminders = [];
  List<Map<String, dynamic>> _vehicles = [];

  String _selectedStatus = 'ALL';
  bool _isLoading = true;
  bool _isChecking = false;
  String? _error;

  static const List<String> _statuses = [
    'ALL',
    'ACTIVE',
    'DUE',
    'OVERDUE',
    'COMPLETED',
  ];

  @override
  void initState() {
    super.initState();
    if (widget.initialReminders != null) {
      _reminders = widget.initialReminders!
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      _vehicles = (widget.initialVehicles ?? const [])
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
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
        MaintenanceReminderService.getReminders(),
        CustomerService.getVehicles(),
      ]);
      if (!mounted) return;
      setState(() {
        _reminders = results[0];
        _vehicles = results[1];
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load maintenance reminders: $error';
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  List<Map<String, dynamic>> get _filteredReminders {
    if (_selectedStatus == 'ALL') return _reminders;
    return _reminders
        .where(
          (r) =>
              (r['status']?.toString().toUpperCase() ?? '') == _selectedStatus,
        )
        .toList();
  }

  Color _statusColor(String status) {
    switch (status.toUpperCase()) {
      case 'OVERDUE':
        return Colors.red;
      case 'DUE':
        return Colors.orange;
      case 'ACTIVE':
        return _remBlue;
      case 'COMPLETED':
        return Colors.green;
      default:
        return Colors.blueGrey;
    }
  }

  String _statusLabel(String status) {
    switch (status.toUpperCase()) {
      case 'ALL':
        return 'All';
      case 'ACTIVE':
        return 'Active';
      case 'DUE':
        return 'Due';
      case 'OVERDUE':
        return 'Overdue';
      case 'COMPLETED':
        return 'Completed';
      case 'DISMISSED':
        return 'Dismissed';
      default:
        return status;
    }
  }

  Future<void> _checkRemindersNow() async {
    if (_isChecking) return;
    setState(() => _isChecking = true);
    try {
      await MaintenanceReminderService.checkReminders();
      await _loadData();
      if (!mounted) return;
      _showMessage('Maintenance reminders evaluated against latest mileage.');
    } catch (error) {
      if (!mounted) return;
      _showMessage('Could not check reminders: $error');
    } finally {
      if (mounted) setState(() => _isChecking = false);
    }
  }

  Future<void> _openCreateReminderDialog() async {
    if (_vehicles.isEmpty) {
      _showMessage('Please add a vehicle first to create a reminder.');
      return;
    }

    int? selectedVehicleId = int.tryParse(_vehicles.first['id'].toString());
    final titleController = TextEditingController();
    final descController = TextEditingController();
    final intervalController = TextEditingController(text: '5000');
    final dueMileageController = TextEditingController();
    final thresholdController = TextEditingController(text: '500');
    DateTime? selectedDueDate;
    final formKey = GlobalKey<FormState>();

    final created = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSaving = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('New Maintenance Reminder'),
              content: Form(
                key: formKey,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      DropdownButtonFormField<int>(
                        initialValue: selectedVehicleId,
                        isExpanded: true,
                        decoration: const InputDecoration(labelText: 'Vehicle'),
                        items: _vehicles.map((v) {
                          final id = int.tryParse(v['id'].toString());
                          final label =
                              '${v['make'] ?? ''} ${v['model'] ?? ''} (${v['registration_number'] ?? ''})'
                                  .trim();
                          return DropdownMenuItem<int>(
                            value: id,
                            child: Text(label, overflow: TextOverflow.ellipsis),
                          );
                        }).toList(),
                        onChanged: (v) =>
                            setDialogState(() => selectedVehicleId = v),
                      ),
                      TextFormField(
                        controller: titleController,
                        decoration: const InputDecoration(
                          labelText: 'Reminder Title (e.g. Oil Change)',
                        ),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      TextFormField(
                        controller: descController,
                        decoration: const InputDecoration(
                          labelText: 'Notes (optional)',
                        ),
                      ),
                      TextFormField(
                        controller: intervalController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Interval (km) — auto-computes due km',
                        ),
                      ),
                      TextFormField(
                        controller: dueMileageController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Explicit Due Mileage (km, optional)',
                        ),
                      ),
                      TextFormField(
                        controller: thresholdController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Warning Threshold (km before due)',
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              selectedDueDate == null
                                  ? 'Due Date: Optional'
                                  : 'Due: ${selectedDueDate!.year}-${selectedDueDate!.month.toString().padLeft(2, '0')}-${selectedDueDate!.day.toString().padLeft(2, '0')}',
                              style: const TextStyle(color: Colors.blueGrey),
                            ),
                          ),
                          TextButton(
                            onPressed: () async {
                              final now = DateTime.now();
                              final picked = await showDatePicker(
                                context: context,
                                initialDate: now.add(const Duration(days: 30)),
                                firstDate: now,
                                lastDate: now.add(const Duration(days: 730)),
                              );
                              if (picked != null) {
                                setDialogState(() => selectedDueDate = picked);
                              }
                            },
                            child: const Text('Pick Date'),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
              actions: [
                TextButton(
                  onPressed: isSaving
                      ? null
                      : () => Navigator.pop(dialogContext, false),
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: isSaving
                      ? null
                      : () async {
                          if (!formKey.currentState!.validate() ||
                              selectedVehicleId == null) {
                            return;
                          }
                          final intervalKm = int.tryParse(
                            intervalController.text.trim(),
                          );
                          final dueMileage = int.tryParse(
                            dueMileageController.text.trim(),
                          );
                          final threshold = int.tryParse(
                            thresholdController.text.trim(),
                          );
                          final dueDateStr = selectedDueDate == null
                              ? null
                              : '${selectedDueDate!.year}-${selectedDueDate!.month.toString().padLeft(2, '0')}-${selectedDueDate!.day.toString().padLeft(2, '0')}';

                          if (intervalKm == null &&
                              dueMileage == null &&
                              dueDateStr == null) {
                            _showMessage(
                              'Provide an interval (km), due mileage, or due date.',
                            );
                            return;
                          }

                          setDialogState(() => isSaving = true);
                          try {
                            await MaintenanceReminderService.createReminder(
                              vehicleId: selectedVehicleId!,
                              title: titleController.text.trim(),
                              description: descController.text.trim(),
                              intervalKm: intervalKm,
                              dueMileage: dueMileage,
                              warningThresholdKm: threshold,
                              dueDate: dueDateStr,
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSaving = false);
                            if (mounted) {
                              _showMessage('Unable to create reminder: $error');
                            }
                          }
                        },
                  child: Text(isSaving ? 'Saving...' : 'Create'),
                ),
              ],
            );
          },
        );
      },
    );

    titleController.dispose();
    descController.dispose();
    intervalController.dispose();
    dueMileageController.dispose();
    thresholdController.dispose();

    if (created == true && mounted) {
      _showMessage('Maintenance reminder created.');
      await _loadData();
    }
  }

  Future<void> _openCompleteDialog(Map<String, dynamic> reminder) async {
    final id = int.tryParse(reminder['id']?.toString() ?? '');
    if (id == null) return;

    final mileageController = TextEditingController(
      text: (reminder['vehicle_current_mileage'] ?? '').toString(),
    );
    bool autoScheduleNext = reminder['interval_km'] != null;

    final completed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSubmitting = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Complete Reminder'),
              content: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextFormField(
                    controller: mileageController,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                      labelText: 'Completed Mileage (km)',
                    ),
                  ),
                  const SizedBox(height: 8),
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    value: autoScheduleNext,
                    onChanged: (v) =>
                        setDialogState(() => autoScheduleNext = v ?? false),
                    title: const Text('Auto-schedule next interval reminder'),
                  ),
                ],
              ),
              actions: [
                TextButton(
                  onPressed: isSubmitting
                      ? null
                      : () => Navigator.pop(dialogContext, false),
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: isSubmitting
                      ? null
                      : () async {
                          final km = int.tryParse(
                            mileageController.text.trim(),
                          );
                          if (widget.initialReminders != null) {
                            reminder['status'] = 'COMPLETED';
                            if (km != null) reminder['completed_mileage'] = km;
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                            return;
                          }

                          setDialogState(() => isSubmitting = true);
                          try {
                            await MaintenanceReminderService.completeReminder(
                              id,
                              completedMileage: km,
                              autoScheduleNext: autoScheduleNext,
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSubmitting = false);
                            if (mounted) {
                              _showMessage('Could not complete: $error');
                            }
                          }
                        },
                  child: Text(isSubmitting ? 'Saving...' : 'Mark Completed'),
                ),
              ],
            );
          },
        );
      },
    );

    mileageController.dispose();

    if (completed == true && mounted) {
      if (widget.initialReminders != null) {
        setState(() {});
      } else {
        await _loadData();
      }
      if (mounted) _showMessage('Reminder marked completed.');
    }
  }

  Future<void> _dismissReminder(Map<String, dynamic> reminder) async {
    final id = int.tryParse(reminder['id']?.toString() ?? '');
    if (id == null) return;

    if (widget.initialReminders != null) {
      setState(() => reminder['status'] = 'DISMISSED');
      return;
    }

    try {
      await MaintenanceReminderService.dismissReminder(id);
      if (!mounted) return;
      await _loadData();
      if (mounted) _showMessage('Reminder dismissed.');
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to dismiss reminder: $error');
    }
  }

  Future<void> _deleteReminder(Map<String, dynamic> reminder) async {
    final id = int.tryParse(reminder['id']?.toString() ?? '');
    if (id == null) return;

    if (widget.initialReminders != null) {
      setState(() => _reminders.remove(reminder));
      return;
    }

    try {
      await MaintenanceReminderService.deleteReminder(id);
      if (!mounted) return;
      setState(() => _reminders.remove(reminder));
      _showMessage('Reminder deleted.');
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to delete reminder: $error');
    }
  }

  Widget _buildReminderCard(Map<String, dynamic> reminder) {
    final title = reminder['title']?.toString() ?? 'Maintenance Reminder';
    final vehicle = reminder['vehicle_display']?.toString() ?? 'Vehicle';
    final status = (reminder['status']?.toString() ?? 'ACTIVE').toUpperCase();
    final color = _statusColor(status);
    final remainingKm = reminder['remaining_km'];
    final dueMileage = reminder['due_mileage'];
    final dueDate = reminder['due_date']?.toString() ?? '';
    final canAct = status == 'ACTIVE' || status == 'DUE' || status == 'OVERDUE';

    String remainingLabel = '';
    if (remainingKm is num) {
      remainingLabel = remainingKm < 0
          ? '${remainingKm.abs()} km overdue'
          : '$remainingKm km remaining';
    }

    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 14),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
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
                    title,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: _remNavy,
                    ),
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: color.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: Text(
                    _statusLabel(status),
                    style: TextStyle(
                      color: color,
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(vehicle, style: const TextStyle(color: Colors.blueGrey)),
            const SizedBox(height: 8),
            Wrap(
              spacing: 12,
              runSpacing: 6,
              children: [
                if (dueMileage != null)
                  Text(
                    'Due at: $dueMileage km',
                    style: const TextStyle(
                      color: _remNavy,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                if (remainingLabel.isNotEmpty)
                  Text(
                    remainingLabel,
                    style: TextStyle(color: color, fontWeight: FontWeight.bold),
                  ),
                if (dueDate.isNotEmpty)
                  Text(
                    'Due date: $dueDate',
                    style: const TextStyle(color: Colors.blueGrey),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                if (canAct) ...[
                  TextButton(
                    onPressed: () => _dismissReminder(reminder),
                    child: const Text('Dismiss'),
                  ),
                  const SizedBox(width: 6),
                  ElevatedButton(
                    onPressed: () => _openCompleteDialog(reminder),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: Colors.green,
                      foregroundColor: Colors.white,
                    ),
                    child: const Text('Complete'),
                  ),
                ],
                IconButton(
                  tooltip: 'Delete reminder',
                  icon: const Icon(
                    Icons.delete_outline,
                    color: Colors.blueGrey,
                    size: 20,
                  ),
                  onPressed: () => _deleteReminder(reminder),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final items = _filteredReminders;

    return Scaffold(
      backgroundColor: _remBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _remNavy,
        elevation: 0,
        title: const Text(
          'Maintenance Reminders',
          style: TextStyle(color: _remNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Check due reminders',
            icon: _isChecking
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.fact_check_outlined),
            onPressed: _isChecking ? null : _checkRemindersNow,
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openCreateReminderDialog,
        backgroundColor: _remBlue,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.add_alarm_rounded),
        label: const Text('New Reminder'),
      ),
      body: RefreshIndicator(
        onRefresh: _loadData,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: _statuses.map((status) {
                    final selected = _selectedStatus == status;
                    return Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(_statusLabel(status)),
                        selected: selected,
                        onSelected: (_) =>
                            setState(() => _selectedStatus = status),
                        selectedColor: _remBlue,
                        backgroundColor: Colors.white,
                        labelStyle: TextStyle(
                          color: selected ? Colors.white : _remNavy,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 16),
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
                              onPressed: _loadData,
                              child: const Text('Retry'),
                            ),
                          ],
                        ),
                      )
                    : items.isEmpty
                    ? ListView(
                        children: const [
                          SizedBox(height: 80),
                          Icon(
                            Icons.alarm_off_rounded,
                            size: 64,
                            color: Colors.blueGrey,
                          ),
                          SizedBox(height: 12),
                          Text(
                            'No maintenance reminders found.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                              color: _remNavy,
                            ),
                          ),
                          SizedBox(height: 6),
                          Text(
                            'Create mileage-based reminders to get alerted before services are due.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: Colors.blueGrey),
                          ),
                        ],
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.only(bottom: 72),
                        itemCount: items.length,
                        itemBuilder: (context, index) =>
                            _buildReminderCard(items[index]),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
