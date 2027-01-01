import 'package:material_ui/material_ui.dart';

import '../services/assistance_service.dart';
import '../services/customer_service.dart';
import '../services/workshop_service.dart';

const Color _assistBlue = Color(0xFF1565C0);
const Color _assistNavy = Color(0xFF102A43);
const Color _assistBg = Color(0xFFF5F7FB);

class RoadsideAssistanceScreen extends StatefulWidget {
  const RoadsideAssistanceScreen({
    super.key,
    this.initialRequests,
    this.isMechanicMode = false,
  });

  final List<Map<String, dynamic>>? initialRequests;
  final bool isMechanicMode;

  @override
  State<RoadsideAssistanceScreen> createState() =>
      _RoadsideAssistanceScreenState();
}

class _RoadsideAssistanceScreenState extends State<RoadsideAssistanceScreen> {
  List<Map<String, dynamic>> _requests = [];
  List<Map<String, dynamic>> _categories = [];
  List<Map<String, dynamic>> _vehicles = [];
  List<Map<String, dynamic>> _branches = [];

  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialRequests != null) {
      _requests = List<Map<String, dynamic>>.from(widget.initialRequests!);
      _isLoading = false;
    } else {
      _loadAll();
    }
  }

  Future<void> _loadAll() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      if (widget.isMechanicMode) {
        final results = await Future.wait([
          AssistanceService.getRequests(),
          AssistanceService.getCategories(),
          WorkshopService.getPublicBranches(),
        ]);

        if (!mounted) return;
        setState(() {
          _requests = results[0];
          _categories = results[1];
          _vehicles = [];
          _branches = results[2];
          _isLoading = false;
        });
      } else {
        final results = await Future.wait([
          AssistanceService.getRequests(),
          AssistanceService.getCategories(),
          CustomerService.getVehicles(),
          WorkshopService.getPublicBranches(),
        ]);

        if (!mounted) return;
        setState(() {
          _requests = results[0];
          _categories = results[1];
          _vehicles = results[2];
          _branches = results[3];
          _isLoading = false;
        });
      }
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load roadside assistance data: $error';
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Color _statusColor(String status) {
    switch (status.toUpperCase()) {
      case 'RESOLVED':
        return Colors.green;
      case 'ACCEPTED':
      case 'IN_PROGRESS':
        return _assistBlue;
      case 'REQUESTED':
        return Colors.deepOrange;
      default:
        return Colors.orange;
    }
  }

  Future<void> _openCreateRequestDialog() async {
    if (_vehicles.isEmpty) {
      _showMessage('Please add a vehicle before requesting assistance.');
      return;
    }
    if (_categories.isEmpty) {
      _showMessage('No assistance categories are available right now.');
      return;
    }

    int? selectedVehicleId = int.tryParse(_vehicles.first['id'].toString());
    int? selectedCategoryId = int.tryParse(_categories.first['id'].toString());
    final descriptionController = TextEditingController();
    final formKey = GlobalKey<FormState>();

    final created = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSubmitting = false;

        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(18),
              ),
              title: const Text(
                'Request Roadside Assistance',
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  color: _assistNavy,
                ),
              ),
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
                        items: _vehicles.map((vehicle) {
                          final id = int.tryParse(vehicle['id'].toString());
                          final label =
                              '${vehicle['make'] ?? ''} ${vehicle['model'] ?? ''} (${vehicle['registration_number'] ?? ''})'
                                  .trim();
                          return DropdownMenuItem<int>(
                            value: id,
                            child: Text(label, overflow: TextOverflow.ellipsis),
                          );
                        }).toList(),
                        onChanged: (value) =>
                            setDialogState(() => selectedVehicleId = value),
                      ),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<int>(
                        initialValue: selectedCategoryId,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Issue Category',
                        ),
                        items: _categories.map((cat) {
                          final id = int.tryParse(cat['id'].toString());
                          return DropdownMenuItem<int>(
                            value: id,
                            child: Text(
                              cat['name']?.toString() ?? 'Category',
                              overflow: TextOverflow.ellipsis,
                            ),
                          );
                        }).toList(),
                        onChanged: (value) =>
                            setDialogState(() => selectedCategoryId = value),
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: descriptionController,
                        maxLines: 3,
                        decoration: const InputDecoration(
                          labelText: 'Describe the problem & location',
                          border: OutlineInputBorder(),
                        ),
                        validator: (value) {
                          if (value == null || value.trim().isEmpty) {
                            return 'Please describe what happened.';
                          }
                          return null;
                        },
                      ),
                    ],
                  ),
                ),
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
                          if (!formKey.currentState!.validate() ||
                              selectedVehicleId == null ||
                              selectedCategoryId == null) {
                            return;
                          }
                          setDialogState(() => isSubmitting = true);
                          try {
                            await AssistanceService.createRequest(
                              vehicleId: selectedVehicleId!,
                              categoryId: selectedCategoryId!,
                              description: descriptionController.text.trim(),
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSubmitting = false);
                            if (mounted) {
                              _showMessage('Failed to create request: $error');
                            }
                          }
                        },
                  child: Text(isSubmitting ? 'Submitting...' : 'Submit'),
                ),
              ],
            );
          },
        );
      },
    );

    descriptionController.dispose();

    if (created == true && mounted) {
      _showMessage('Assistance request created.');
      await _loadAll();
    }
  }

  Future<void> _acceptRequest(int requestId) async {
    if (widget.initialRequests != null) {
      setState(() {
        final match = _requests.where(
          (item) => int.tryParse(item['id']?.toString() ?? '') == requestId,
        );
        if (match.isNotEmpty) {
          match.first['status'] = 'ACCEPTED';
        }
      });
      _showMessage('Assistance request accepted.');
      return;
    }

    try {
      await AssistanceService.acceptRequest(requestId);
      if (!mounted) return;
      _showMessage('Assistance request accepted.');
      await _loadAll();
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to accept request: $error');
    }
  }

  Future<void> _resolveRequest(int requestId) async {
    if (widget.initialRequests != null) {
      setState(() {
        final match = _requests.where(
          (item) => int.tryParse(item['id']?.toString() ?? '') == requestId,
        );
        if (match.isNotEmpty) {
          match.first['status'] = 'RESOLVED';
        }
      });
      _showMessage('Assistance request marked resolved.');
      return;
    }

    try {
      await AssistanceService.resolveRequest(requestId);
      if (!mounted) return;
      _showMessage('Assistance request marked resolved.');
      await _loadAll();
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to resolve request: $error');
    }
  }

  Future<void> _dispatchMechanic(int requestId) async {
    if (_branches.isEmpty) {
      _showMessage('No active workshop branches are available.');
      return;
    }

    int? selectedBranchId = int.tryParse(_branches.first['id'].toString());
    List<Map<String, dynamic>> availableMechanics = [];
    bool loadingMechanics = false;

    Future<void> fetchMechanics(
      int? branchId,
      void Function(void Function()) setDialogState,
    ) async {
      if (branchId == null) return;
      setDialogState(() => loadingMechanics = true);
      try {
        final mechanics = await AssistanceService.getAvailableMechanics(
          branchId,
        );
        setDialogState(() {
          availableMechanics = mechanics;
          loadingMechanics = false;
        });
      } catch (_) {
        setDialogState(() {
          availableMechanics = [];
          loadingMechanics = false;
        });
      }
    }

    bool initialized = false;

    final branchId = await showDialog<int>(
      context: context,
      builder: (dialogContext) {
        return StatefulBuilder(
          builder: (context, setDialogState) {
            if (!initialized) {
              initialized = true;
              fetchMechanics(selectedBranchId, setDialogState);
            }
            return AlertDialog(
              title: const Text('Select Workshop Branch'),
              content: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  DropdownButtonFormField<int>(
                    initialValue: selectedBranchId,
                    isExpanded: true,
                    items: _branches.map((branch) {
                      final id = int.tryParse(branch['id'].toString());
                      final label =
                          '${branch['workshop_name'] ?? 'Workshop'} - ${branch['name'] ?? ''}'
                              .trim();
                      return DropdownMenuItem<int>(
                        value: id,
                        child: Text(label, overflow: TextOverflow.ellipsis),
                      );
                    }).toList(),
                    onChanged: (value) {
                      setDialogState(() => selectedBranchId = value);
                      fetchMechanics(value, setDialogState);
                    },
                  ),
                  const SizedBox(height: 12),
                  if (loadingMechanics)
                    const LinearProgressIndicator()
                  else
                    Text(
                      availableMechanics.isEmpty
                          ? 'No mechanics currently listed available at this branch.'
                          : '${availableMechanics.length} mechanic(s) currently available.',
                      style: const TextStyle(
                        color: Colors.blueGrey,
                        fontSize: 12,
                      ),
                    ),
                ],
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(dialogContext),
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: () =>
                      Navigator.pop(dialogContext, selectedBranchId),
                  child: const Text('Request Mechanic'),
                ),
              ],
            );
          },
        );
      },
    );

    if (branchId == null || !mounted) return;

    try {
      await AssistanceService.requestMechanic(
        requestId: requestId,
        branchId: branchId,
      );
      if (!mounted) return;
      _showMessage('Mechanic requested from selected branch.');
      await _loadAll();
    } catch (error) {
      if (!mounted) return;
      _showMessage('Could not request mechanic: $error');
    }
  }

  Widget _buildRequestCard(Map<String, dynamic> request) {
    final id = int.tryParse(request['id']?.toString() ?? '');
    final status = request['status']?.toString() ?? 'PENDING';
    final color = _statusColor(status);
    final category = request['category_name']?.toString() ?? 'Assistance';
    final vehicle = request['vehicle_name']?.toString() ?? 'Vehicle';
    final description = request['description']?.toString() ?? '';
    final mechanic = request['mechanic_name']?.toString() ?? '';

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
                    category,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: _assistNavy,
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
                    status,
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
            Text(
              vehicle,
              style: const TextStyle(
                color: _assistBlue,
                fontWeight: FontWeight.w600,
              ),
            ),
            if (description.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(description, style: const TextStyle(color: Colors.blueGrey)),
            ],
            if (mechanic.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(
                'Assigned mechanic: $mechanic',
                style: const TextStyle(
                  color: _assistNavy,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ],
            if (!widget.isMechanicMode &&
                status.toUpperCase() == 'PENDING' &&
                id != null) ...[
              const SizedBox(height: 12),
              Align(
                alignment: Alignment.centerRight,
                child: OutlinedButton.icon(
                  onPressed: () => _dispatchMechanic(id),
                  icon: const Icon(Icons.build_rounded, size: 18),
                  label: const Text('Request Mechanic'),
                ),
              ),
            ],
            if (widget.isMechanicMode &&
                status.toUpperCase() == 'REQUESTED' &&
                id != null) ...[
              const SizedBox(height: 12),
              Align(
                alignment: Alignment.centerRight,
                child: ElevatedButton.icon(
                  onPressed: () => _acceptRequest(id),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: _assistBlue,
                    foregroundColor: Colors.white,
                  ),
                  icon: const Icon(Icons.check_rounded, size: 18),
                  label: const Text('Accept Request'),
                ),
              ),
            ],
            if (widget.isMechanicMode &&
                (status.toUpperCase() == 'ACCEPTED' ||
                    status.toUpperCase() == 'IN_PROGRESS') &&
                id != null) ...[
              const SizedBox(height: 12),
              Align(
                alignment: Alignment.centerRight,
                child: ElevatedButton.icon(
                  onPressed: () => _resolveRequest(id),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.green,
                    foregroundColor: Colors.white,
                  ),
                  icon: const Icon(Icons.task_alt_rounded, size: 18),
                  label: const Text('Mark Resolved'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _assistBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _assistNavy,
        elevation: 0,
        title: const Text(
          'Roadside Assistance',
          style: TextStyle(color: _assistNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadAll,
          ),
        ],
      ),
      floatingActionButton: widget.isMechanicMode
          ? null
          : FloatingActionButton.extended(
              onPressed: _openCreateRequestDialog,
              backgroundColor: _assistBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.sos_rounded),
              label: const Text('New Help Request'),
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
                      onPressed: _loadAll,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : RefreshIndicator(
              onRefresh: _loadAll,
              child: _requests.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: const [
                        SizedBox(height: 80),
                        Icon(
                          Icons.car_crash_outlined,
                          size: 64,
                          color: Colors.blueGrey,
                        ),
                        SizedBox(height: 12),
                        Text(
                          'No roadside assistance requests yet.',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _assistNavy,
                          ),
                        ),
                        SizedBox(height: 6),
                        Text(
                          'Tap "New Help Request" whenever you need quick mechanical help.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.fromLTRB(18, 18, 18, 88),
                      itemCount: _requests.length,
                      itemBuilder: (context, index) =>
                          _buildRequestCard(_requests[index]),
                    ),
            ),
    );
  }
}
