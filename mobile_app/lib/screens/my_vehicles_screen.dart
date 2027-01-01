import 'package:material_ui/material_ui.dart';

import '../services/customer_service.dart';
import 'vehicle_service_records_screen.dart';

const Color myVehiclesBlue = Color(0xFF1565C0);
const Color myVehiclesNavy = Color(0xFF102A43);
const Color myVehiclesBackground = Color(0xFFF5F7FB);

class MyVehiclesScreen extends StatefulWidget {
  const MyVehiclesScreen({
    super.key,
    this.initialVehicles,
    this.onVehiclesChanged,
  });

  final List<Map<String, dynamic>>? initialVehicles;
  final ValueChanged<List<Map<String, dynamic>>>? onVehiclesChanged;

  @override
  State<MyVehiclesScreen> createState() => _MyVehiclesScreenState();
}

class _MyVehiclesScreenState extends State<MyVehiclesScreen> {
  List<Map<String, dynamic>> _vehicles = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialVehicles != null) {
      _vehicles = widget.initialVehicles!
          .map((vehicle) => Map<String, dynamic>.from(vehicle))
          .toList();
      _isLoading = false;
    } else {
      _loadVehicles();
    }
  }

  Future<void> _loadVehicles() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final vehicles = await CustomerService.getVehicles();
      if (!mounted) return;
      setState(() {
        _vehicles = vehicles;
        _isLoading = false;
      });
      _notifyChanges();
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load vehicles: $error';
      });
    }
  }

  void _notifyChanges() {
    widget.onVehiclesChanged?.call(
      _vehicles.map((vehicle) => Map<String, dynamic>.from(vehicle)).toList(),
    );
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _addVehicle() async {
    final result = await Navigator.pushNamed(context, '/add-vehicle');
    if (!mounted || result == null) return;

    if (widget.initialVehicles != null && result is Map) {
      setState(() => _vehicles.add(Map<String, dynamic>.from(result)));
      _notifyChanges();
      _showMessage('Vehicle added.');
      return;
    }

    await _loadVehicles();
    if (mounted) {
      _showMessage('Vehicle added and synced.');
    }
  }

  Future<void> _editVehicle(Map<String, dynamic> vehicle) async {
    final id = int.tryParse(vehicle['id']?.toString() ?? '');
    final makeController = TextEditingController(
      text: vehicle['make']?.toString() ?? '',
    );
    final modelController = TextEditingController(
      text: vehicle['model']?.toString() ?? '',
    );
    final yearController = TextEditingController(
      text: vehicle['year']?.toString() ?? '',
    );
    final regController = TextEditingController(
      text:
          vehicle['registration_number']?.toString() ??
          vehicle['registrationNumber']?.toString() ??
          '',
    );
    final colorController = TextEditingController(
      text: vehicle['color']?.toString() ?? '',
    );
    final mileageController = TextEditingController(
      text: (vehicle['current_mileage'] ?? vehicle['mileage'] ?? 0).toString(),
    );
    final nicknameController = TextEditingController(
      text: vehicle['nickname']?.toString() ?? '',
    );
    const vehicleTypes = ['CAR', 'SUV', 'TRUCK', 'VAN', 'MOTORCYCLE', 'OTHER'];
    final existingType =
        (vehicle['vehicle_type']?.toString() ??
                vehicle['type']?.toString() ??
                'CAR')
            .toUpperCase();
    String selectedVehicleType = vehicleTypes.contains(existingType)
        ? existingType
        : 'CAR';
    final formKey = GlobalKey<FormState>();

    final saved = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSaving = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Edit Vehicle'),
              content: Form(
                key: formKey,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      TextFormField(
                        controller: makeController,
                        decoration: const InputDecoration(labelText: 'Make'),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      TextFormField(
                        controller: modelController,
                        decoration: const InputDecoration(labelText: 'Model'),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      TextFormField(
                        controller: yearController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(labelText: 'Year'),
                        validator: (v) => int.tryParse(v?.trim() ?? '') == null
                            ? 'Enter valid year'
                            : null,
                      ),
                      TextFormField(
                        controller: regController,
                        decoration: const InputDecoration(
                          labelText: 'Registration Number',
                        ),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      DropdownButtonFormField<String>(
                        initialValue: selectedVehicleType,
                        decoration: const InputDecoration(
                          labelText: 'Vehicle Type',
                        ),
                        items: vehicleTypes
                            .map(
                              (t) => DropdownMenuItem(value: t, child: Text(t)),
                            )
                            .toList(),
                        onChanged: (value) {
                          if (value != null) {
                            setDialogState(() => selectedVehicleType = value);
                          }
                        },
                      ),
                      TextFormField(
                        controller: mileageController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Current Mileage (km)',
                        ),
                        validator: (v) {
                          final parsed = int.tryParse(v?.trim() ?? '');
                          if (parsed == null || parsed < 0) {
                            return 'Enter non-negative km';
                          }
                          return null;
                        },
                      ),
                      TextFormField(
                        controller: colorController,
                        decoration: const InputDecoration(labelText: 'Color'),
                      ),
                      TextFormField(
                        controller: nicknameController,
                        decoration: const InputDecoration(
                          labelText: 'Nickname (optional)',
                        ),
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
                          if (!formKey.currentState!.validate()) return;
                          final parsedYear = int.parse(
                            yearController.text.trim(),
                          );
                          final parsedMileage = int.parse(
                            mileageController.text.trim(),
                          );
                          if (widget.initialVehicles != null || id == null) {
                            vehicle['make'] = makeController.text.trim();
                            vehicle['model'] = modelController.text.trim();
                            vehicle['year'] = parsedYear;
                            vehicle['registration_number'] = regController.text
                                .trim();
                            vehicle['vehicle_type'] = selectedVehicleType;
                            vehicle['current_mileage'] = parsedMileage;
                            vehicle['color'] = colorController.text.trim();
                            vehicle['nickname'] = nicknameController.text
                                .trim();
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                            return;
                          }

                          setDialogState(() => isSaving = true);
                          try {
                            await CustomerService.updateVehicle(
                              id,
                              make: makeController.text.trim(),
                              model: modelController.text.trim(),
                              year: parsedYear,
                              registrationNumber: regController.text.trim(),
                              vehicleType: selectedVehicleType,
                              currentMileage: parsedMileage,
                              color: colorController.text.trim(),
                              nickname: nicknameController.text.trim(),
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSaving = false);
                            if (mounted) {
                              _showMessage('Could not update vehicle: $error');
                            }
                          }
                        },
                  child: Text(isSaving ? 'Saving...' : 'Save'),
                ),
              ],
            );
          },
        );
      },
    );

    makeController.dispose();
    modelController.dispose();
    yearController.dispose();
    regController.dispose();
    colorController.dispose();
    mileageController.dispose();
    nicknameController.dispose();

    if (saved == true && mounted) {
      if (widget.initialVehicles != null) {
        setState(() {});
        _notifyChanges();
      } else {
        await _loadVehicles();
      }
      if (mounted) _showMessage('Vehicle updated successfully.');
    }
  }

  Future<void> _removeVehicle(int index) async {
    final vehicle = _vehicles[index];
    final id = int.tryParse(vehicle['id']?.toString() ?? '');
    final name = '${vehicle['make'] ?? ''} ${vehicle['model'] ?? ''}'.trim();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('Remove Vehicle?'),
          content: Text('Do you want to remove $name from your vehicles?'),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext, true),
              style: FilledButton.styleFrom(backgroundColor: Colors.red),
              child: const Text('Remove'),
            ),
          ],
        );
      },
    );

    if (confirmed != true || !mounted) return;

    if (widget.initialVehicles != null || id == null) {
      setState(() => _vehicles.removeAt(index));
      _notifyChanges();
      _showMessage('Vehicle removed.');
      return;
    }

    try {
      await CustomerService.deleteVehicle(id);
      if (!mounted) return;
      await _loadVehicles();
      if (mounted) _showMessage('Vehicle removed.');
    } catch (error) {
      if (!mounted) return;
      _showMessage('Could not remove vehicle: $error');
    }
  }

  Widget _buildVehicleCard(int index, Map<String, dynamic> vehicle) {
    final make = vehicle['make']?.toString() ?? '';
    final model = vehicle['model']?.toString() ?? '';
    final year = vehicle['year']?.toString() ?? '';
    final reg =
        vehicle['registration_number']?.toString() ??
        vehicle['registrationNumber']?.toString() ??
        '';
    final fuel =
        vehicle['fuel_type']?.toString() ??
        vehicle['fuelType']?.toString() ??
        '';
    final transmission = vehicle['transmission']?.toString() ?? '';
    final color = vehicle['color']?.toString() ?? '';
    final vehicleType =
        vehicle['vehicle_type']?.toString() ??
        vehicle['type']?.toString() ??
        '';
    final mileage =
        vehicle['service_mileage_km'] ??
        vehicle['current_mileage'] ??
        vehicle['mileage'];
    final lastOil = vehicle['last_oil_change'] is Map
        ? Map<String, dynamic>.from(vehicle['last_oil_change'] as Map)
        : null;
    final vehicleId = int.tryParse(vehicle['id']?.toString() ?? '');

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
              children: [
                Container(
                  height: 48,
                  width: 48,
                  decoration: BoxDecoration(
                    color: const Color(0xFFEAF3FF),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Icon(
                    Icons.directions_car_rounded,
                    color: myVehiclesBlue,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '$make $model${year.isNotEmpty ? ' ($year)' : ''}'
                            .trim(),
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                          color: myVehiclesNavy,
                        ),
                      ),
                      if (reg.isNotEmpty)
                        Text(
                          reg,
                          style: const TextStyle(color: Colors.blueGrey),
                        ),
                    ],
                  ),
                ),
                IconButton(
                  tooltip: 'Edit vehicle',
                  icon: const Icon(Icons.edit_outlined, color: myVehiclesBlue),
                  onPressed: () => _editVehicle(vehicle),
                ),
                IconButton(
                  tooltip: 'Remove vehicle',
                  icon: const Icon(Icons.delete_outline, color: Colors.red),
                  onPressed: () => _removeVehicle(index),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              children: [
                if (vehicleType.isNotEmpty) _badge(vehicleType),
                if (mileage != null) _badge('$mileage km'),
                if (fuel.isNotEmpty) _badge(fuel),
                if (transmission.isNotEmpty) _badge(transmission),
                if (color.isNotEmpty) _badge(color),
              ],
            ),
            if (lastOil != null) ...[
              const SizedBox(height: 8),
              Text(
                'Last Oil Change: ${lastOil['oil_changed_date'] ?? ''} '
                '(${lastOil['oil_change_mileage_km'] ?? ''} km)'
                '${lastOil['next_oil_change_mileage_km'] != null ? ' • Next: ${lastOil['next_oil_change_mileage_km']} km' : ''}',
                style: const TextStyle(fontSize: 12, color: Colors.blueGrey),
              ),
            ],
            if (vehicleId != null) ...[
              const SizedBox(height: 10),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton.icon(
                  onPressed: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => VehicleServiceRecordsScreen(
                          vehicleId: vehicleId,
                          vehicleLabel: '$make $model'.trim(),
                        ),
                      ),
                    ).then((_) {
                      if (mounted && widget.initialVehicles == null) {
                        _loadVehicles();
                      }
                    });
                  },
                  icon: const Icon(Icons.oil_barrel_outlined, size: 17),
                  label: const Text('Oil & Service Records'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _badge(String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: const Color(0xFFF1F5FB),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Text(
        text,
        style: const TextStyle(
          color: myVehiclesNavy,
          fontSize: 12,
          fontWeight: FontWeight.w500,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: myVehiclesBackground,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: myVehiclesNavy,
        elevation: 0,
        title: const Text(
          'My Vehicles',
          style: TextStyle(color: myVehiclesNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh vehicles',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadVehicles,
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _addVehicle,
        backgroundColor: myVehiclesBlue,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.add),
        label: const Text('Add Vehicle'),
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
                    Text(
                      _error!,
                      textAlign: TextAlign.center,
                      style: const TextStyle(color: Colors.red),
                    ),
                    const SizedBox(height: 12),
                    ElevatedButton(
                      onPressed: _loadVehicles,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : RefreshIndicator(
              onRefresh: _loadVehicles,
              child: _vehicles.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: const [
                        SizedBox(height: 80),
                        Icon(
                          Icons.directions_car_outlined,
                          size: 64,
                          color: Colors.blueGrey,
                        ),
                        SizedBox(height: 12),
                        Text(
                          'No vehicles registered yet.',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: myVehiclesNavy,
                          ),
                        ),
                        SizedBox(height: 6),
                        Text(
                          'Tap "Add Vehicle" to register your first vehicle.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.fromLTRB(18, 18, 18, 88),
                      itemCount: _vehicles.length,
                      itemBuilder: (context, index) =>
                          _buildVehicleCard(index, _vehicles[index]),
                    ),
            ),
    );
  }
}
