import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/staff_service.dart';

class BookingActionsHelper {
  static Future<String?> _pickFutureDateTimeIso(
    BuildContext context, {
    String title = 'Select Date & Time',
  }) async {
    final now = DateTime.now();
    final initialDate = now.add(const Duration(days: 1));
    final pickedDate = await showDatePicker(
      context: context,
      initialDate: initialDate,
      firstDate: DateTime(now.year, now.month, now.day),
      lastDate: now.add(const Duration(days: 180)),
      helpText: title,
    );
    if (pickedDate == null || !context.mounted) return null;

    final pickedTime = await showTimePicker(
      context: context,
      initialTime: const TimeOfDay(hour: 10, minute: 0),
      helpText: title,
    );
    if (pickedTime == null || !context.mounted) return null;

    final combined = DateTime(
      pickedDate.year,
      pickedDate.month,
      pickedDate.day,
      pickedTime.hour,
      pickedTime.minute,
    );
    if (!combined.isAfter(DateTime.now())) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please select a future date and time.')),
      );
      return null;
    }
    return combined.toUtc().toIso8601String();
  }

  static Future<bool> confirmBooking(
    BuildContext context,
    int appointmentId,
  ) async {
    final iso = await _pickFutureDateTimeIso(
      context,
      title: 'Confirm Appointment Time',
    );
    if (iso == null || !context.mounted) return false;

    try {
      await AppointmentService.confirmAppointment(
        appointmentId,
        scheduledDatetime: iso,
      );
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Booking confirmed successfully.')),
        );
      }
      return true;
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to confirm booking: $error')),
        );
      }
      return false;
    }
  }

  static Future<bool> proposeAlternative(
    BuildContext context,
    int appointmentId,
  ) async {
    final iso = await _pickFutureDateTimeIso(
      context,
      title: 'Propose Alternative Time',
    );
    if (iso == null || !context.mounted) return false;

    try {
      await AppointmentService.proposeAlternative(
        appointmentId,
        proposedDatetime: iso,
      );
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Alternative time proposed.')),
        );
      }
      return true;
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to propose alternative: $error')),
        );
      }
      return false;
    }
  }

  static Future<bool> rejectBooking(
    BuildContext context,
    int appointmentId,
  ) async {
    final reason = await showDialog<String>(
      context: context,
      builder: (_) => const _TextReasonDialog(
        title: 'Reject Booking',
        label: 'Rejection Reason *',
        confirmLabel: 'Reject',
        requiredReason: true,
        isDestructive: true,
      ),
    );
    if (reason == null || !context.mounted) return false;

    try {
      await AppointmentService.rejectAppointment(appointmentId, reason: reason);
      if (context.mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(const SnackBar(content: Text('Booking rejected.')));
      }
      return true;
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to reject booking: $error')),
        );
      }
      return false;
    }
  }

  static Future<bool> cancelBooking(
    BuildContext context,
    int appointmentId,
  ) async {
    final reason = await showDialog<String>(
      context: context,
      builder: (_) => const _TextReasonDialog(
        title: 'Cancel Booking',
        label: 'Cancellation Reason (optional)',
        confirmLabel: 'Cancel Booking',
        requiredReason: false,
        isDestructive: true,
      ),
    );
    if (reason == null || !context.mounted) return false;

    try {
      await AppointmentService.cancelAppointment(appointmentId, reason: reason);
      if (context.mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(const SnackBar(content: Text('Booking cancelled.')));
      }
      return true;
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to cancel booking: $error')),
        );
      }
      return false;
    }
  }

  static Future<bool> assignMechanic(
    BuildContext context, {
    required int appointmentId,
    required int branchId,
  }) async {
    List<Map<String, dynamic>> staff = [];
    try {
      staff = await StaffService.getStaff(branchId);
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to load branch mechanics: $error')),
        );
      }
      return false;
    }
    if (!context.mounted) return false;

    final mechanics = staff.where((member) {
      final isActive = member['is_active'] != false;
      final role = (member['role']?.toString() ?? '').toUpperCase();
      return isActive && (role.isEmpty || role == 'MECHANIC');
    }).toList();

    if (mechanics.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('No active mechanics found for this branch.'),
        ),
      );
      return false;
    }

    final selectedId = await showDialog<int>(
      context: context,
      builder: (_) => _AssignMechanicDialog(mechanics: mechanics),
    );
    if (selectedId == null || !context.mounted) return false;

    try {
      await AppointmentService.assignMechanic(
        appointmentId,
        mechanicId: selectedId,
      );
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Mechanic assigned successfully.')),
        );
      }
      return true;
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to assign mechanic: $error')),
        );
      }
      return false;
    }
  }
}

class _TextReasonDialog extends StatefulWidget {
  const _TextReasonDialog({
    required this.title,
    required this.label,
    required this.confirmLabel,
    required this.requiredReason,
    required this.isDestructive,
  });

  final String title;
  final String label;
  final String confirmLabel;
  final bool requiredReason;
  final bool isDestructive;

  @override
  State<_TextReasonDialog> createState() => _TextReasonDialogState();
}

class _TextReasonDialogState extends State<_TextReasonDialog> {
  final _formKey = GlobalKey<FormState>();
  final _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.title),
      content: Form(
        key: _formKey,
        child: TextFormField(
          controller: _controller,
          maxLines: 3,
          decoration: InputDecoration(
            labelText: widget.label,
            border: const OutlineInputBorder(),
          ),
          validator: widget.requiredReason
              ? (v) => v == null || v.trim().isEmpty
                    ? 'Please enter a reason.'
                    : null
              : null,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Back'),
        ),
        ElevatedButton(
          style: widget.isDestructive
              ? ElevatedButton.styleFrom(
                  backgroundColor: Colors.red,
                  foregroundColor: Colors.white,
                )
              : null,
          onPressed: () {
            if (!_formKey.currentState!.validate()) return;
            Navigator.pop(context, _controller.text.trim());
          },
          child: Text(widget.confirmLabel),
        ),
      ],
    );
  }
}

class _AssignMechanicDialog extends StatefulWidget {
  const _AssignMechanicDialog({required this.mechanics});

  final List<Map<String, dynamic>> mechanics;

  @override
  State<_AssignMechanicDialog> createState() => _AssignMechanicDialogState();
}

class _AssignMechanicDialogState extends State<_AssignMechanicDialog> {
  int? _selectedMechanicId;

  @override
  void initState() {
    super.initState();
    _selectedMechanicId = int.tryParse(
      widget.mechanics.first['id']?.toString() ?? '',
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Assign Mechanic'),
      content: DropdownButtonFormField<int>(
        initialValue: _selectedMechanicId,
        isExpanded: true,
        decoration: const InputDecoration(
          labelText: 'Select Mechanic',
          border: OutlineInputBorder(),
        ),
        items: widget.mechanics.map((m) {
          final id = int.tryParse(m['id']?.toString() ?? '');
          final name = m['full_name']?.toString().trim().isNotEmpty == true
              ? m['full_name'].toString().trim()
              : m['user_name']?.toString() ??
                    m['email']?.toString() ??
                    'Mechanic #$id';
          return DropdownMenuItem<int>(
            value: id,
            child: Text(name, overflow: TextOverflow.ellipsis),
          );
        }).toList(),
        onChanged: (v) => setState(() => _selectedMechanicId = v),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _selectedMechanicId == null
              ? null
              : () => Navigator.pop(context, _selectedMechanicId),
          child: const Text('Assign'),
        ),
      ],
    );
  }
}
