import 'package:material_ui/material_ui.dart';

import '../services/appointment_service.dart';
import '../services/customer_service.dart';
import '../services/workshop_service.dart';

class BookServiceScreen extends StatefulWidget {
  final int? branchId;
  final String workshopName;
  final String workshopLocation;

  const BookServiceScreen({
    super.key,
    this.branchId,
    this.workshopName = 'Selected Workshop',
    this.workshopLocation = 'Workshop Location',
  });

  @override
  State<BookServiceScreen> createState() => _BookServiceScreenState();
}

class _BookServiceScreenState extends State<BookServiceScreen> {
  final _formKey = GlobalKey<FormState>();
  final _remarksController = TextEditingController();

  List<Map<String, dynamic>> _branches = [];
  List<Map<String, dynamic>> _vehicles = [];
  List<Map<String, dynamic>> _services = [];
  List<Map<String, dynamic>> _availableSlots = [];

  int? _selectedBranchId;
  int? _selectedVehicleId;
  int? _selectedServiceId;
  String? _selectedSlotIso;
  String? _selectedSlotLabel;

  String _selectedWorkshopName = 'Selected Workshop';
  String _selectedWorkshopLocation = 'Workshop Location';

  DateTime? _selectedDate;

  bool _isLoadingInitial = true;
  bool _isLoadingServices = false;
  bool _isLoadingSlots = false;
  bool _isSubmitting = false;
  bool _branchClosedOnDate = false;
  String? _loadError;

  @override
  void initState() {
    super.initState();
    _selectedBranchId = widget.branchId;
    if (widget.workshopName != 'Selected Workshop') {
      _selectedWorkshopName = widget.workshopName;
      _selectedWorkshopLocation = widget.workshopLocation;
    }
    _loadInitialData();
  }

  @override
  void dispose() {
    _remarksController.dispose();
    super.dispose();
  }

  Future<void> _loadInitialData() async {
    setState(() {
      _isLoadingInitial = true;
      _loadError = null;
    });

    try {
      final results = await Future.wait([
        WorkshopService.getPublicBranches(),
        CustomerService.getVehicles(),
      ]);

      final branches = results[0];
      final vehicles = results[1];

      if (!mounted) return;

      int? initialBranchId = _selectedBranchId;
      if (initialBranchId == null &&
          widget.workshopName != 'Selected Workshop') {
        final match = branches.where((b) {
          final wName = b['workshop_name']?.toString() ?? '';
          final bName = b['name']?.toString() ?? '';
          return wName == widget.workshopName ||
              '$wName - $bName' == widget.workshopName;
        });
        if (match.isNotEmpty) {
          initialBranchId = int.tryParse(match.first['id'].toString());
        }
      }

      if (initialBranchId != null) {
        final matched = branches.where(
          (b) => int.tryParse(b['id'].toString()) == initialBranchId,
        );
        if (matched.isNotEmpty) {
          _applyBranchLabels(matched.first);
        }
      }

      setState(() {
        _branches = branches;
        _vehicles = vehicles;
        _selectedBranchId = initialBranchId;
        if (vehicles.length == 1) {
          _selectedVehicleId = int.tryParse(vehicles.first['id'].toString());
        }
        _isLoadingInitial = false;
      });

      if (initialBranchId != null) {
        await _loadBranchServices(initialBranchId);
      }
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoadingInitial = false;
        _loadError = 'Unable to load booking data: $error';
      });
    }
  }

  void _applyBranchLabels(Map<String, dynamic> branch) {
    final workshopName = branch['workshop_name']?.toString() ?? 'Workshop';
    final branchName = branch['name']?.toString() ?? '';
    final address = branch['address']?.toString() ?? '';
    final city = branch['city']?.toString() ?? '';

    _selectedWorkshopName = branchName.isNotEmpty
        ? '$workshopName - $branchName'
        : workshopName;

    final locationParts = [
      if (address.isNotEmpty) address,
      if (city.isNotEmpty) city,
    ];
    _selectedWorkshopLocation = locationParts.isNotEmpty
        ? locationParts.join(', ')
        : 'Workshop Location';
  }

  Future<void> _loadBranchServices(int branchId) async {
    setState(() {
      _isLoadingServices = true;
      _services = [];
      _selectedServiceId = null;
      _availableSlots = [];
      _selectedSlotIso = null;
      _selectedSlotLabel = null;
    });

    try {
      final services = await WorkshopService.getPublicBranchServices(branchId);
      if (!mounted) return;

      setState(() {
        _services = services;
        _isLoadingServices = false;
      });

      if (_selectedDate != null) {
        await _loadAvailableSlots();
      }
    } catch (error) {
      if (!mounted) return;
      setState(() => _isLoadingServices = false);
      _showMessage('Could not load branch services: $error');
    }
  }

  String _formatDateIso(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  Future<void> _loadAvailableSlots() async {
    if (_selectedBranchId == null || _selectedDate == null) return;

    setState(() {
      _isLoadingSlots = true;
      _availableSlots = [];
      _selectedSlotIso = null;
      _selectedSlotLabel = null;
      _branchClosedOnDate = false;
    });

    try {
      final response = await WorkshopService.getAvailableSlots(
        _selectedBranchId!,
        date: _formatDateIso(_selectedDate!),
        serviceId: _selectedServiceId,
      );

      if (!mounted) return;

      final isClosed = response['is_closed'] == true;
      final rawSlots = response['slots'] is List
          ? (response['slots'] as List)
                .map((item) => Map<String, dynamic>.from(item as Map))
                .toList()
          : <Map<String, dynamic>>[];

      setState(() {
        _branchClosedOnDate = isClosed;
        _availableSlots = rawSlots;
        _isLoadingSlots = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() => _isLoadingSlots = false);
      _showMessage('Could not load available slots: $error');
    }
  }

  Future<void> _onBranchChanged(int? branchId) async {
    if (branchId == null) return;

    final branch = _branches.firstWhere(
      (item) => int.tryParse(item['id'].toString()) == branchId,
      orElse: () => <String, dynamic>{},
    );

    setState(() {
      _selectedBranchId = branchId;
      if (branch.isNotEmpty) {
        _applyBranchLabels(branch);
      }
    });

    await _loadBranchServices(branchId);
  }

  Future<void> _pickDate() async {
    final today = DateTime.now();

    final date = await showDatePicker(
      context: context,
      initialDate: _selectedDate ?? today,
      firstDate: today,
      lastDate: today.add(const Duration(days: 90)),
    );

    if (date != null) {
      setState(() {
        _selectedDate = date;
      });
      await _loadAvailableSlots();
    }
  }

  Future<void> _pickCustomTime() async {
    if (_selectedDate == null) {
      _showMessage('Please choose an appointment date first.');
      return;
    }

    final picked = await showTimePicker(
      context: context,
      initialTime: const TimeOfDay(hour: 10, minute: 0),
    );

    if (picked == null || !mounted) return;

    final combined = DateTime(
      _selectedDate!.year,
      _selectedDate!.month,
      _selectedDate!.day,
      picked.hour,
      picked.minute,
    );

    setState(() {
      _selectedSlotIso = combined.toUtc().toIso8601String();
      _selectedSlotLabel = picked.format(context);
    });
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _confirmBooking() async {
    if (!_formKey.currentState!.validate()) return;

    if (_selectedBranchId == null ||
        _selectedVehicleId == null ||
        _selectedServiceId == null) {
      _showMessage('Please select a workshop, vehicle, and service.');
      return;
    }

    if (_selectedDate == null || _selectedSlotIso == null) {
      _showMessage('Please select an appointment date and time slot.');
      return;
    }

    setState(() => _isSubmitting = true);

    try {
      final created = await AppointmentService.createAppointment(
        branchId: _selectedBranchId!,
        vehicleId: _selectedVehicleId!,
        serviceId: _selectedServiceId!,
        preferredDatetime: _selectedSlotIso!,
        customerNotes: _remarksController.text.trim(),
      );

      if (!mounted) return;

      setState(() => _isSubmitting = false);

      final serviceName = created['service_name']?.toString() ?? 'Service';
      final workshopName =
          created['workshop_name']?.toString() ?? _selectedWorkshopName;

      await showDialog<void>(
        context: context,
        builder: (dialogContext) {
          return AlertDialog(
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(18),
            ),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(
                  Icons.check_circle_rounded,
                  color: Colors.green,
                  size: 65,
                ),
                const SizedBox(height: 15),
                const Text(
                  'Booking Request Submitted',
                  style: TextStyle(fontSize: 21, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 10),
                const Text(
                  'Your service appointment request has been submitted.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 16),
                Text(
                  '$workshopName\n'
                  '$serviceName\n'
                  '${_formatDateIso(_selectedDate!)} at ${_selectedSlotLabel ?? ''}',
                  textAlign: TextAlign.center,
                ),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () {
                  Navigator.pop(dialogContext);
                  Navigator.pop(context, created);
                },
                child: const Text('Done'),
              ),
            ],
          );
        },
      );
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      _showMessage('Unable to submit booking: $error');
    }
  }

  String _vehicleLabel(Map<String, dynamic> vehicle) {
    final make = vehicle['make']?.toString() ?? '';
    final model = vehicle['model']?.toString() ?? '';
    final reg = vehicle['registration_number']?.toString() ?? '';
    final name = '$make $model'.trim();
    return reg.isNotEmpty ? '$name ($reg)' : name;
  }

  String _branchLabel(Map<String, dynamic> branch) {
    final workshopName = branch['workshop_name']?.toString() ?? 'Workshop';
    final branchName = branch['name']?.toString() ?? '';
    final city = branch['city']?.toString() ?? '';
    final title = branchName.isNotEmpty
        ? '$workshopName - $branchName'
        : workshopName;
    return city.isNotEmpty ? '$title ($city)' : title;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF5F7FB),
      appBar: AppBar(
        title: const Text(
          'Book a Service',
          style: TextStyle(
            color: Color(0xFF102A43),
            fontWeight: FontWeight.bold,
          ),
        ),
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF102A43),
        elevation: 0,
      ),
      body: _isLoadingInitial
          ? const Center(child: CircularProgressIndicator())
          : _loadError != null
          ? Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      _loadError!,
                      textAlign: TextAlign.center,
                      style: const TextStyle(color: Colors.red),
                    ),
                    const SizedBox(height: 16),
                    ElevatedButton(
                      onPressed: _loadInitialData,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 650),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _workshopCard(),
                        const SizedBox(height: 25),

                        _heading('Select Workshop Branch'),
                        const SizedBox(height: 10),
                        DropdownButtonFormField<int>(
                          initialValue: _selectedBranchId,
                          isExpanded: true,
                          decoration: _decoration(
                            'Choose workshop branch',
                            Icons.store_rounded,
                          ),
                          items: _branches.map((branch) {
                            final id = int.tryParse(branch['id'].toString());
                            return DropdownMenuItem<int>(
                              value: id,
                              child: Text(
                                _branchLabel(branch),
                                overflow: TextOverflow.ellipsis,
                              ),
                            );
                          }).toList(),
                          onChanged: _onBranchChanged,
                          validator: (value) => value == null
                              ? 'Please select a workshop branch'
                              : null,
                        ),

                        const SizedBox(height: 22),

                        _heading('Select Your Vehicle'),
                        const SizedBox(height: 10),
                        if (_vehicles.isEmpty)
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(14),
                            decoration: BoxDecoration(
                              color: Colors.orange.withValues(alpha: 0.1),
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: const Text(
                              'No vehicles found. Add a vehicle from your dashboard first.',
                              style: TextStyle(color: Color(0xFF102A43)),
                            ),
                          )
                        else
                          DropdownButtonFormField<int>(
                            initialValue: _selectedVehicleId,
                            isExpanded: true,
                            decoration: _decoration(
                              'Choose vehicle',
                              Icons.directions_car_rounded,
                            ),
                            items: _vehicles.map((vehicle) {
                              final id = int.tryParse(vehicle['id'].toString());
                              return DropdownMenuItem<int>(
                                value: id,
                                child: Text(
                                  _vehicleLabel(vehicle),
                                  overflow: TextOverflow.ellipsis,
                                ),
                              );
                            }).toList(),
                            onChanged: (value) {
                              setState(() => _selectedVehicleId = value);
                            },
                            validator: (value) => value == null
                                ? 'Please select a vehicle'
                                : null,
                          ),

                        const SizedBox(height: 22),

                        _heading('Select Service'),
                        const SizedBox(height: 10),
                        if (_isLoadingServices)
                          const Padding(
                            padding: EdgeInsets.symmetric(vertical: 12),
                            child: LinearProgressIndicator(),
                          )
                        else
                          DropdownButtonFormField<int>(
                            initialValue: _selectedServiceId,
                            isExpanded: true,
                            decoration: _decoration(
                              _selectedBranchId == null
                                  ? 'Select a workshop first'
                                  : 'Choose service',
                              Icons.build_rounded,
                            ),
                            items: _services.map((service) {
                              final id = int.tryParse(service['id'].toString());
                              final name = service['name']?.toString() ?? '';
                              final price = service['price']?.toString() ?? '';
                              final label = price.isNotEmpty
                                  ? '$name (Rs. $price)'
                                  : name;
                              return DropdownMenuItem<int>(
                                value: id,
                                child: Text(
                                  label,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              );
                            }).toList(),
                            onChanged: (value) {
                              setState(() => _selectedServiceId = value);
                              if (_selectedDate != null) {
                                _loadAvailableSlots();
                              }
                            },
                            validator: (value) => value == null
                                ? 'Please select a service'
                                : null,
                          ),

                        const SizedBox(height: 22),

                        _heading('Appointment Date'),
                        const SizedBox(height: 10),
                        InkWell(
                          onTap: _pickDate,
                          child: InputDecorator(
                            decoration: _decoration(
                              'Select appointment date',
                              Icons.calendar_month_rounded,
                            ),
                            child: Text(
                              _selectedDate == null
                                  ? 'Choose a date'
                                  : _formatDateIso(_selectedDate!),
                              style: TextStyle(
                                color: _selectedDate == null
                                    ? Colors.grey
                                    : const Color(0xFF102A43),
                              ),
                            ),
                          ),
                        ),

                        const SizedBox(height: 22),

                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            _heading('Available Time Slots'),
                            TextButton.icon(
                              onPressed: _pickCustomTime,
                              icon: const Icon(Icons.access_time, size: 18),
                              label: const Text('Custom Time'),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        if (_isLoadingSlots)
                          const Padding(
                            padding: EdgeInsets.symmetric(vertical: 12),
                            child: LinearProgressIndicator(),
                          )
                        else if (_branchClosedOnDate)
                          const Text(
                            'This branch is closed on the selected date. Please pick another date or choose a custom preferred time.',
                            style: TextStyle(color: Colors.redAccent),
                          )
                        else if (_availableSlots.isEmpty)
                          Text(
                            _selectedDate == null
                                ? 'Select a branch and date to view available slots.'
                                : _selectedSlotLabel != null
                                ? 'Selected preferred time: $_selectedSlotLabel'
                                : 'No preset slots found for this date. Use Custom Time above to request a preferred time.',
                            style: const TextStyle(color: Colors.blueGrey),
                          )
                        else
                          Wrap(
                            spacing: 10,
                            runSpacing: 10,
                            children: _availableSlots.map((slot) {
                              final iso =
                                  slot['start_datetime']?.toString() ?? '';
                              final start =
                                  slot['start_time']?.toString() ?? '';
                              final end = slot['end_time']?.toString() ?? '';
                              final label = end.isNotEmpty
                                  ? '$start - $end'
                                  : start;
                              final selected = _selectedSlotIso == iso;

                              return ChoiceChip(
                                label: Text(label),
                                selected: selected,
                                selectedColor: const Color(0xFFDCEBFF),
                                onSelected: (_) {
                                  setState(() {
                                    _selectedSlotIso = iso;
                                    _selectedSlotLabel = label;
                                  });
                                },
                              );
                            }).toList(),
                          ),

                        const SizedBox(height: 22),

                        _heading('Additional Remarks'),
                        const SizedBox(height: 10),
                        TextFormField(
                          controller: _remarksController,
                          maxLines: 4,
                          decoration: _decoration(
                            'Describe any issue or special request',
                            Icons.notes_rounded,
                          ),
                        ),

                        const SizedBox(height: 30),

                        SizedBox(
                          width: double.infinity,
                          height: 54,
                          child: ElevatedButton.icon(
                            onPressed: _isSubmitting ? null : _confirmBooking,
                            icon: _isSubmitting
                                ? const SizedBox(
                                    width: 18,
                                    height: 18,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                      color: Colors.white,
                                    ),
                                  )
                                : const Icon(Icons.check_circle_outline),
                            label: Text(
                              _isSubmitting
                                  ? 'Submitting Booking...'
                                  : 'Confirm Booking',
                              style: const TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFF1565C0),
                              foregroundColor: Colors.white,
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(14),
                              ),
                            ),
                          ),
                        ),

                        const SizedBox(height: 25),
                      ],
                    ),
                  ),
                ),
              ),
            ),
    );
  }

  Widget _workshopCard() {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE5EAF0)),
      ),
      child: Row(
        children: [
          const CircleAvatar(
            radius: 27,
            backgroundColor: Color(0xFFEAF3FF),
            child: Icon(
              Icons.car_repair_rounded,
              color: Color(0xFF1565C0),
              size: 30,
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Selected Workshop',
                  style: TextStyle(color: Colors.blueGrey, fontSize: 12),
                ),
                const SizedBox(height: 5),
                Text(
                  _selectedBranchId == null &&
                          _selectedWorkshopName == 'Selected Workshop'
                      ? 'No workshop selected'
                      : _selectedWorkshopName,
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                    color: Color(0xFF102A43),
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  _selectedBranchId == null &&
                          _selectedWorkshopLocation == 'Workshop Location'
                      ? 'Please choose a workshop branch below'
                      : _selectedWorkshopLocation,
                  style: const TextStyle(color: Colors.blueGrey, fontSize: 12),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _heading(String title) {
    return Text(
      title,
      style: const TextStyle(
        color: Color(0xFF102A43),
        fontSize: 16,
        fontWeight: FontWeight.bold,
      ),
    );
  }

  InputDecoration _decoration(String hint, IconData icon) {
    return InputDecoration(
      hintText: hint,
      prefixIcon: Icon(icon, color: const Color(0xFF1565C0)),
      filled: true,
      fillColor: Colors.white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 15, vertical: 16),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(13),
        borderSide: const BorderSide(color: Color(0xFFE5EAF0)),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(13),
        borderSide: const BorderSide(color: Color(0xFFE5EAF0)),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(13),
        borderSide: const BorderSide(color: Color(0xFF1565C0), width: 1.5),
      ),
    );
  }
}
