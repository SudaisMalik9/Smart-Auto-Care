import 'package:material_ui/material_ui.dart';

import '../services/workshop_service.dart';

class OperatingHoursScreen extends StatefulWidget {
  final int branchId;
  final String branchName;

  const OperatingHoursScreen({
    super.key,
    required this.branchId,
    required this.branchName,
  });

  @override
  State<OperatingHoursScreen> createState() => _OperatingHoursScreenState();
}

class _OperatingHoursScreenState extends State<OperatingHoursScreen> {
  static const Color blue = Color(0xFF1565C0);
  static const Color navy = Color(0xFF102A43);

  final List<String> weekdays = const [
    'Monday',
    'Tuesday',
    'Wednesday',
    'Thursday',
    'Friday',
    'Saturday',
    'Sunday',
  ];

  List<Map<String, dynamic>> operatingHours = [];

  bool isLoading = true;
  bool isSaving = false;

  @override
  void initState() {
    super.initState();
    _loadHours();
  }

  Future<void> _loadHours() async {
    if (mounted) {
      setState(() => isLoading = true);
    }

    try {
      final result = await WorkshopService.getOperatingHours(widget.branchId);

      if (!mounted) return;

      setState(() {
        operatingHours = result;
      });
    } catch (e) {
      _showMessage('Could not load operating hours: $e');
    } finally {
      if (mounted) {
        setState(() => isLoading = false);
      }
    }
  }

  Map<String, dynamic>? _recordForDay(int weekday) {
    for (final record in operatingHours) {
      if (int.tryParse(record['weekday'].toString()) == weekday) {
        return record;
      }
    }
    return null;
  }

  TimeOfDay? _parseTime(dynamic value) {
    if (value == null) return null;

    final parts = value.toString().split(':');

    if (parts.length < 2) return null;

    final hour = int.tryParse(parts[0]);
    final minute = int.tryParse(parts[1]);

    if (hour == null || minute == null) return null;

    return TimeOfDay(hour: hour, minute: minute);
  }

  String _formatTime(TimeOfDay time) {
    return '${time.hour.toString().padLeft(2, '0')}:'
        '${time.minute.toString().padLeft(2, '0')}:00';
  }

  String _displayTime(dynamic value) {
    final time = _parseTime(value);

    if (time == null) return '--:--';

    return time.format(context);
  }

  void _showMessage(String message) {
    if (!mounted) return;

    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _editDay(int weekday) async {
    final existing = _recordForDay(weekday);

    bool isClosed = existing?['is_closed'] == true;

    TimeOfDay? opening = _parseTime(existing?['opening_time']);

    TimeOfDay? closing = _parseTime(existing?['closing_time']);

    final result = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (dialogContext) {
        return StatefulBuilder(
          builder: (context, refreshDialog) {
            return AlertDialog(
              title: Text(weekdays[weekday]),
              content: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Closed on this day'),
                    value: isClosed,
                    onChanged: (value) {
                      refreshDialog(() {
                        isClosed = value ?? false;
                      });
                    },
                  ),
                  if (!isClosed) ...[
                    const SizedBox(height: 12),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Opening Time'),
                      subtitle: Text(
                        opening?.format(context) ?? 'Select opening time',
                      ),
                      trailing: const Icon(Icons.access_time),
                      onTap: () async {
                        final selected = await showTimePicker(
                          context: dialogContext,
                          initialTime:
                              opening ?? const TimeOfDay(hour: 9, minute: 0),
                        );

                        if (selected != null) {
                          refreshDialog(() {
                            opening = selected;
                          });
                        }
                      },
                    ),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Closing Time'),
                      subtitle: Text(
                        closing?.format(context) ?? 'Select closing time',
                      ),
                      trailing: const Icon(Icons.access_time),
                      onTap: () async {
                        final selected = await showTimePicker(
                          context: dialogContext,
                          initialTime:
                              closing ?? const TimeOfDay(hour: 18, minute: 0),
                        );

                        if (selected != null) {
                          refreshDialog(() {
                            closing = selected;
                          });
                        }
                      },
                    ),
                  ],
                ],
              ),
              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.pop(dialogContext);
                  },
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: () {
                    Navigator.pop(dialogContext, {
                      'is_closed': isClosed,
                      'opening': opening,
                      'closing': closing,
                    });
                  },
                  child: const Text('Save'),
                ),
              ],
            );
          },
        );
      },
    );

    if (result == null) return;

    final closed = result['is_closed'] as bool;
    final start = result['opening'] as TimeOfDay?;
    final end = result['closing'] as TimeOfDay?;

    if (!closed) {
      if (start == null || end == null) {
        _showMessage('Please select both opening and closing times.');
        return;
      }

      final startMinutes = start.hour * 60 + start.minute;
      final endMinutes = end.hour * 60 + end.minute;

      if (endMinutes <= startMinutes) {
        _showMessage('Closing time must be later than opening time.');
        return;
      }
    }

    await _saveDay(
      weekday: weekday,
      existing: existing,
      isClosed: closed,
      opening: start,
      closing: end,
    );
  }

  Future<void> _saveDay({
    required int weekday,
    required Map<String, dynamic>? existing,
    required bool isClosed,
    required TimeOfDay? opening,
    required TimeOfDay? closing,
  }) async {
    setState(() => isSaving = true);

    try {
      if (existing == null) {
        await WorkshopService.createOperatingHours(
          widget.branchId,
          weekday: weekday,
          isClosed: isClosed,
          openingTime: opening == null ? null : _formatTime(opening),
          closingTime: closing == null ? null : _formatTime(closing),
        );
      } else {
        final hoursId = int.parse(existing['id'].toString());

        await WorkshopService.updateOperatingHours(hoursId, {
          'weekday': weekday,
          'is_closed': isClosed,
          'opening_time': isClosed ? null : _formatTime(opening!),
          'closing_time': isClosed ? null : _formatTime(closing!),
        });
      }

      await _loadHours();

      _showMessage('Operating hours saved successfully.');
    } catch (e) {
      _showMessage('Could not save operating hours: $e');
    } finally {
      if (mounted) {
        setState(() => isSaving = false);
      }
    }
  }

  Future<void> _deleteDay(int weekday) async {
    final existing = _recordForDay(weekday);

    if (existing == null) return;

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Remove Operating Hours'),
        content: Text(
          'Remove the operating-hours record for '
          '${weekdays[weekday]}?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Remove', style: TextStyle(color: Colors.red)),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    try {
      await WorkshopService.deleteOperatingHours(
        int.parse(existing['id'].toString()),
      );

      await _loadHours();

      _showMessage('Operating-hours record removed.');
    } catch (e) {
      _showMessage('Could not remove operating hours: $e');
    }
  }

  Widget _dayCard(int weekday) {
    final record = _recordForDay(weekday);

    final configured = record != null;
    final closed = record?['is_closed'] == true;

    String schedule;

    if (!configured) {
      schedule = 'Not configured';
    } else if (closed) {
      schedule = 'Closed';
    } else {
      schedule =
          '${_displayTime(record['opening_time'])} - '
          '${_displayTime(record['closing_time'])}';
    }

    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 11),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: Color(0xFFE5EAF0)),
      ),
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 5),
        leading: CircleAvatar(
          backgroundColor: const Color(0xFFEAF3FF),
          child: Icon(
            closed ? Icons.event_busy : Icons.access_time,
            color: blue,
          ),
        ),
        title: Text(
          weekdays[weekday],
          style: const TextStyle(color: navy, fontWeight: FontWeight.bold),
        ),
        subtitle: Text(schedule),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            IconButton(
              tooltip: 'Edit',
              icon: const Icon(Icons.edit_outlined, color: blue),
              onPressed: isSaving ? null : () => _editDay(weekday),
            ),
            if (configured)
              IconButton(
                tooltip: 'Remove',
                icon: const Icon(Icons.delete_outline, color: Colors.red),
                onPressed: isSaving ? null : () => _deleteDay(weekday),
              ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF5F7FB),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: navy,
        elevation: 0,
        title: const Text(
          'Operating Hours',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: isLoading || isSaving ? null : _loadHours,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: isLoading
          ? const Center(child: CircularProgressIndicator())
          : Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 20, 20, 10),
                  child: Card(
                    elevation: 0,
                    color: Colors.white,
                    child: ListTile(
                      leading: const Icon(
                        Icons.storefront,
                        color: blue,
                        size: 30,
                      ),
                      title: Text(
                        widget.branchName,
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          color: navy,
                        ),
                      ),
                      subtitle: const Text('Branch operating schedule'),
                    ),
                  ),
                ),
                if (isSaving) const LinearProgressIndicator(),
                Expanded(
                  child: ListView.builder(
                    padding: const EdgeInsets.fromLTRB(20, 5, 20, 20),
                    itemCount: weekdays.length,
                    itemBuilder: (context, index) {
                      return _dayCard(index);
                    },
                  ),
                ),
              ],
            ),
    );
  }
}
