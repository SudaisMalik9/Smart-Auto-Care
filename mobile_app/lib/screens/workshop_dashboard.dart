import 'package:material_ui/material_ui.dart';

import '../services/repair_service.dart';
import '../widgets/booking_actions_helper.dart';
import 'branch_applications_screen.dart';
import 'branch_manager_invitations_screen.dart';
import 'invoices_screen.dart';
import 'login_screen.dart';
import 'mechanic_job_details_screen.dart';
import 'notifications_screen.dart';
import 'operating_hours_screen.dart';
import 'roadside_assistance_screen.dart';
import 'staff_management_screen.dart';
import 'workshop_chat_screen.dart';
import 'workshop_reviews_screen.dart';
import '../services/auth_service.dart';
import '../services/appointment_service.dart';
import '../services/workshop_service.dart';
import 'website_qr_scanner_screen.dart';

const Color workshopBlue = Color(0xFF1565C0);
const Color workshopNavy = Color(0xFF102A43);
const Color workshopBackground = Color(0xFFF5F7FB);

class WorkshopDashboard extends StatefulWidget {
  const WorkshopDashboard({super.key});

  @override
  State<WorkshopDashboard> createState() => _WorkshopDashboardState();
}

class _WorkshopDashboardState extends State<WorkshopDashboard> {
  int _selectedIndex = 0;
  bool _chatTabVisited = false;

  bool _isLoading = true;
  String? _error;

  List<Map<String, dynamic>> workshops = [];
  List<Map<String, dynamic>> branches = [];
  List<Map<String, dynamic>> services = [];
  List<Map<String, dynamic>> departments = [];

  List<Map<String, dynamic>> _appointments = [];
  bool _isAppointmentsLoading = false;
  String? _appointmentsError;

  List<Map<String, dynamic>> _repairJobs = [];
  bool _isRepairJobsLoading = false;
  String? _repairJobsError;

  List<Map<String, dynamic>> _suspensionStatuses = [];
  List<Map<String, dynamic>> _reapprovalRequests = [];

  Map<String, dynamic>? selectedWorkshop;
  Map<String, dynamic>? selectedBranch;

  int get workshopId => int.parse(selectedWorkshop!['id'].toString());
  int get branchId => int.parse(selectedBranch!['id'].toString());

  @override
  void initState() {
    super.initState();
    _loadWorkshopData();
  }

  void _message(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  int _id(Map<String, dynamic> item) => int.parse(item['id'].toString());

  Future<void> _loadWorkshopData() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final result = await WorkshopService.getWorkshops();
      if (!mounted) return;

      workshops = result;

      if (workshops.isEmpty) {
        setState(() {
          selectedWorkshop = null;
          selectedBranch = null;
          branches = [];
          services = [];
          departments = [];
          _appointments = [];
          _appointmentsError = null;
          _repairJobs = [];
          _repairJobsError = null;
          _isRepairJobsLoading = false;
        });
        return;
      }

      final previousWorkshopId = selectedWorkshop == null
          ? null
          : _id(selectedWorkshop!);

      selectedWorkshop = workshops.firstWhere(
        (item) => previousWorkshopId != null && _id(item) == previousWorkshopId,
        orElse: () => workshops.first,
      );

      await Future.wait([_loadBranches(), _loadSuspensionData()]);
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _loadSuspensionData() async {
    try {
      final results = await Future.wait([
        WorkshopService.getOwnerSuspensionStatus(),
        WorkshopService.getReapprovalRequests(),
      ]);
      if (!mounted) return;
      setState(() {
        _suspensionStatuses = results[0];
        _reapprovalRequests = results[1];
      });
    } catch (_) {
      // Non-fatal if moderation data is unavailable.
    }
  }

  Map<String, dynamic>? get _selectedWorkshopSuspension {
    if (selectedWorkshop == null) return null;
    final currentId = workshopId;
    for (final item in _suspensionStatuses) {
      final id = int.tryParse(
        (item['workshop_id'] ?? item['id'])?.toString() ?? '',
      );
      if (id == currentId && item['is_suspended'] == true) {
        return item;
      }
    }
    return null;
  }

  Map<String, dynamic>? get _latestReapprovalForSelected {
    if (selectedWorkshop == null) return null;
    final currentId = workshopId;
    for (final req in _reapprovalRequests) {
      final wId = int.tryParse(req['workshop']?.toString() ?? '');
      if (wId == currentId) return req;
    }
    return null;
  }

  Future<void> _openReapprovalDialog() async {
    if (selectedWorkshop == null) return;
    final messageController = TextEditingController();
    final formKey = GlobalKey<FormState>();

    final submitted = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSubmitting = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Request Workshop Re-Approval'),
              content: Form(
                key: formKey,
                child: TextFormField(
                  controller: messageController,
                  maxLines: 4,
                  decoration: const InputDecoration(
                    labelText: 'Appeal Message *',
                    hintText: 'Explain the corrective actions taken to resolve the suspension.',
                    border: OutlineInputBorder(),
                  ),
                  validator: (v) => v == null || v.trim().isEmpty
                      ? 'Please enter an appeal message'
                      : null,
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
                          if (!formKey.currentState!.validate()) return;
                          setDialogState(() => isSubmitting = true);
                          try {
                            await WorkshopService.submitReapprovalRequest(
                              workshopId: workshopId,
                              message: messageController.text.trim(),
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSubmitting = false);
                            _message('Could not submit appeal: $error');
                          }
                        },
                  child: Text(isSubmitting ? 'Submitting...' : 'Submit Appeal'),
                ),
              ],
            );
          },
        );
      },
    );

    messageController.dispose();

    if (submitted == true && mounted) {
      _message('Re-approval appeal submitted to administrators.');
      await _loadSuspensionData();
    }
  }

  Widget _buildSuspensionBanner() {
    final suspension = _selectedWorkshopSuspension;
    if (suspension == null) return const SizedBox.shrink();

    final reason =
        suspension['reason']?.toString() ??
        suspension['suspension_reason']?.toString() ??
        'Suspended by administrator';
    final isIndefinite =
        suspension['indefinite'] == true ||
        suspension['suspension_is_indefinite'] == true;
    final until = suspension['suspension_until']?.toString() ?? '';
    final latestAppeal = _latestReapprovalForSelected;
    final appealStatus = latestAppeal?['status']?.toString().toUpperCase();

    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 18),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFFFFEBEE),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.red.shade300),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.warning_amber_rounded, color: Colors.red.shade700),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Workshop Suspended',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                    color: Colors.red.shade900,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text('Reason: $reason', style: TextStyle(color: Colors.red.shade900)),
          const SizedBox(height: 4),
          Text(
            isIndefinite
                ? 'Duration: Indefinite (requires admin re-approval)'
                : until.isNotEmpty
                ? 'Suspended until: $until'
                : 'Timed suspension active',
            style: TextStyle(color: Colors.red.shade800, fontSize: 13),
          ),
          if (appealStatus != null) ...[
            const SizedBox(height: 6),
            Text(
              'Latest Appeal Status: $appealStatus',
              style: const TextStyle(
                fontWeight: FontWeight.w600,
                color: workshopNavy,
              ),
            ),
          ],
          if (appealStatus != 'PENDING') ...[
            const SizedBox(height: 10),
            ElevatedButton.icon(
              onPressed: _openReapprovalDialog,
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.red.shade700,
                foregroundColor: Colors.white,
              ),
              icon: const Icon(Icons.gavel_rounded, size: 18),
              label: const Text('Request Re-Approval'),
            ),
          ],
        ],
      ),
    );
  }

  Future<void> _showDepartmentEditor({Map<String, dynamic>? existing}) async {
    if (selectedBranch == null) return;
    final nameController = TextEditingController(
      text: existing?['name']?.toString() ?? '',
    );
    final descController = TextEditingController(
      text: existing?['description']?.toString() ?? '',
    );
    final formKey = GlobalKey<FormState>();

    final saved = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSaving = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: Text(
                existing == null ? 'Add Department' : 'Edit Department',
              ),
              content: Form(
                key: formKey,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    TextFormField(
                      controller: nameController,
                      decoration: const InputDecoration(
                        labelText: 'Department Name *',
                      ),
                      validator: (v) =>
                          v == null || v.trim().isEmpty ? 'Required' : null,
                    ),
                    TextFormField(
                      controller: descController,
                      decoration: const InputDecoration(
                        labelText: 'Description (optional)',
                      ),
                    ),
                  ],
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
                          setDialogState(() => isSaving = true);
                          try {
                            if (existing == null) {
                              await WorkshopService.createDepartment(
                                branchId,
                                name: nameController.text.trim(),
                                description: descController.text.trim(),
                              );
                            } else {
                              await WorkshopService.updateDepartment(
                                _id(existing),
                                {
                                  'name': nameController.text.trim(),
                                  'description': descController.text.trim(),
                                },
                              );
                            }
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSaving = false);
                            _message('Could not save department: $error');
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

    nameController.dispose();
    descController.dispose();

    if (saved == true && mounted) {
      _message(
        existing == null ? 'Department created.' : 'Department updated.',
      );
      await _loadBranchData();
    }
  }

  Future<void> _deleteDepartment(Map<String, dynamic> dept) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Delete Department?'),
        content: Text('Delete "${dept['name']}" from this branch?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    try {
      await WorkshopService.deleteDepartment(_id(dept));
      _message('Department deleted.');
      await _loadBranchData();
    } catch (error) {
      _message('Could not delete department: $error');
    }
  }

  void _openBranchApplications() {
    if (selectedWorkshop == null) return;
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (context) => BranchApplicationsScreen(
          workshopId: workshopId,
          workshopName: selectedWorkshop!['name'].toString(),
        ),
      ),
    );
  }

  void _openBranchManagerInvites() {
    if (selectedBranch == null) {
      _message('Select a branch first.');
      return;
    }
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (context) => BranchManagerInvitationsScreen(
          branchId: branchId,
          branchName: selectedBranch!['name'].toString(),
        ),
      ),
    );
  }

  void _openRoadsideAssistance() {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (context) =>
            const RoadsideAssistanceScreen(isMechanicMode: true),
      ),
    );
  }

  void _openInvoices() {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (context) => InvoicesScreen(
          branchId: selectedBranch != null ? branchId : null,
          canManage: true,
        ),
      ),
    );
  }

  Future<void> _loadBranches() async {
    if (selectedWorkshop == null) return;

    final result = await WorkshopService.getBranches(workshopId);
    if (!mounted) return;

    branches = result;

    if (branches.isEmpty) {
      setState(() {
        selectedBranch = null;
        services = [];
        departments = [];
        _appointments = [];
        _appointmentsError = null;
        _repairJobs = [];
        _repairJobsError = null;
        _isRepairJobsLoading = false;
      });
      return;
    }

    final previousBranchId = selectedBranch == null
        ? null
        : _id(selectedBranch!);

    selectedBranch = branches.firstWhere(
      (item) => previousBranchId != null && _id(item) == previousBranchId,
      orElse: () {
        return branches.firstWhere(
          (item) => item['is_primary'] == true,
          orElse: () => branches.first,
        );
      },
    );

    await _loadBranchData();
  }

  Future<void> _loadBranchData() async {
    if (selectedBranch == null) return;

    await Future.wait([
      () async {
        try {
          final results = await Future.wait([
            WorkshopService.getServices(branchId),
            WorkshopService.getDepartments(branchId),
          ]);
          if (!mounted) return;
          setState(() {
            services = results[0];
            departments = results[1];
          });
        } catch (e) {
          _message('Could not load branch information: $e');
        }
      }(),
      _loadAppointments(),
      _loadRepairJobs(),
    ]);
  }

  Future<void> _loadAppointments() async {
    if (selectedBranch == null) {
      if (!mounted) return;
      setState(() {
        _appointments = [];
        _appointmentsError = null;
        _isAppointmentsLoading = false;
      });
      return;
    }

    if (mounted) {
      setState(() {
        _isAppointmentsLoading = true;
        _appointmentsError = null;
      });
    }

    try {
      final result = await AppointmentService.getAppointments(
        branchId: branchId,
      );
      if (!mounted) return;
      setState(() => _appointments = result);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _appointmentsError = e.toString().replaceFirst('Exception: ', '');
      });
    } finally {
      if (mounted) {
        setState(() => _isAppointmentsLoading = false);
      }
    }
  }

  Future<void> _loadRepairJobs() async {
    if (!mounted) return;

    if (selectedBranch == null) {
      if (!mounted) return;

      setState(() {
        _repairJobs = [];
        _repairJobsError = null;
        _isRepairJobsLoading = false;
      });
      return;
    }

    setState(() {
      _isRepairJobsLoading = true;
      _repairJobsError = null;
    });

    try {
      final result = await RepairService.getRepairJobs(branchId: branchId);

      if (!mounted) return;

      setState(() {
        _repairJobs = result;
      });
    } catch (e) {
      if (!mounted) return;

      setState(() {
        _repairJobsError = e.toString().replaceFirst('Exception: ', '');
      });
    } finally {
      if (mounted) {
        setState(() {
          _isRepairJobsLoading = false;
        });
      }
    }
  }

  Future<void> _selectWorkshop(int id) async {
    final selected = workshops.firstWhere((item) => _id(item) == id);

    setState(() {
      selectedWorkshop = selected;
      selectedBranch = null;
      branches = [];
      services = [];
      departments = [];
      _appointments = [];
      _appointmentsError = null;
      _repairJobs = [];
      _repairJobsError = null;
      _isRepairJobsLoading = false;
      _isLoading = true;
    });

    try {
      await Future.wait([_loadBranches(), _loadSuspensionData()]);
    } catch (e) {
      _message('Could not load branches: $e');
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _selectBranch(int id) async {
    final selected = branches.firstWhere((item) => _id(item) == id);

    setState(() {
      selectedBranch = selected;
      services = [];
      departments = [];
      _repairJobs = [];
      _repairJobsError = null;
      _isRepairJobsLoading = false;
      _isLoading = true;
    });

    try {
      await _loadBranchData();
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  // ------------------------------------------------------------
  // CREATE WORKSHOP
  // ------------------------------------------------------------

  Future<void> _createWorkshop() async {
    final name = TextEditingController();
    final description = TextEditingController();
    final email = TextEditingController();
    final phone = TextEditingController();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Create Workshop'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                decoration: const InputDecoration(labelText: 'Workshop Name *'),
              ),
              TextField(
                controller: description,
                decoration: const InputDecoration(labelText: 'Description'),
              ),
              TextField(
                controller: email,
                decoration: const InputDecoration(labelText: 'Business Email'),
              ),
              TextField(
                controller: phone,
                decoration: const InputDecoration(labelText: 'Phone'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Create'),
          ),
        ],
      ),
    );

    if (confirmed != true) {
      name.dispose();
      description.dispose();
      email.dispose();
      phone.dispose();
      return;
    }

    if (name.text.trim().isEmpty) {
      _message('Workshop name is required.');
      name.dispose();
      description.dispose();
      email.dispose();
      phone.dispose();
      return;
    }

    try {
      await WorkshopService.createWorkshop(
        name: name.text.trim(),
        description: description.text.trim(),
        email: email.text.trim(),
        phone: phone.text.trim(),
      );

      _message('Workshop created successfully.');
      await _loadWorkshopData();
    } catch (e) {
      _message('Could not create workshop: $e');
    } finally {
      name.dispose();
      description.dispose();
      email.dispose();
      phone.dispose();
    }
  }

  // ------------------------------------------------------------
  // CREATE BRANCH
  // ------------------------------------------------------------

  Future<void> _createBranch() async {
    if (selectedWorkshop == null) return;

    final name = TextEditingController();
    final address = TextEditingController();
    final city = TextEditingController();
    final phone = TextEditingController();
    final email = TextEditingController();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Add Workshop Branch'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                decoration: const InputDecoration(labelText: 'Branch Name *'),
              ),
              TextField(
                controller: address,
                decoration: const InputDecoration(labelText: 'Address *'),
              ),
              TextField(
                controller: city,
                decoration: const InputDecoration(labelText: 'City *'),
              ),
              TextField(
                controller: phone,
                decoration: const InputDecoration(labelText: 'Phone'),
              ),
              TextField(
                controller: email,
                decoration: const InputDecoration(labelText: 'Email'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Create Branch'),
          ),
        ],
      ),
    );

    if (confirmed != true) {
      name.dispose();
      address.dispose();
      city.dispose();
      phone.dispose();
      email.dispose();
      return;
    }

    if (name.text.trim().isEmpty ||
        address.text.trim().isEmpty ||
        city.text.trim().isEmpty) {
      _message('Branch name, address and city are required.');
      name.dispose();
      address.dispose();
      city.dispose();
      phone.dispose();
      email.dispose();
      return;
    }

    try {
      await WorkshopService.createBranch(
        workshopId,
        name: name.text.trim(),
        address: address.text.trim(),
        city: city.text.trim(),
        phone: phone.text.trim(),
        email: email.text.trim(),
      );

      _message('Branch created successfully.');
      await _loadWorkshopData();
    } catch (e) {
      _message('Could not create branch: $e');
    } finally {
      name.dispose();
      address.dispose();
      city.dispose();
      phone.dispose();
      email.dispose();
    }
  }

  // ------------------------------------------------------------
  // SERVICE MANAGEMENT
  // ------------------------------------------------------------

  Future<void> _showServiceEditor({Map<String, dynamic>? service}) async {
    if (selectedBranch == null) {
      _message('Create or select a branch first.');
      return;
    }

    final name = TextEditingController(
      text: service?['name']?.toString() ?? '',
    );
    final price = TextEditingController(
      text: service?['price']?.toString() ?? '',
    );
    final description = TextEditingController(
      text: service?['description']?.toString() ?? '',
    );
    final duration = TextEditingController(
      text: service?['estimated_duration_minutes']?.toString() ?? '60',
    );

    int? departmentId = service?['department'] is int
        ? service!['department'] as int
        : int.tryParse(service?['department']?.toString() ?? '');

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, refreshDialog) => AlertDialog(
          title: Text(service == null ? 'Add Service' : 'Edit Service'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(
                  controller: name,
                  decoration: const InputDecoration(
                    labelText: 'Service Name *',
                  ),
                ),
                TextField(
                  controller: price,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  decoration: const InputDecoration(labelText: 'Price (PKR) *'),
                ),
                TextField(
                  controller: duration,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Estimated Duration (minutes) *',
                  ),
                ),
                TextField(
                  controller: description,
                  maxLines: 3,
                  decoration: const InputDecoration(labelText: 'Description'),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<int>(
                  initialValue: departmentId,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Department (Optional)',
                  ),
                  items: [
                    const DropdownMenuItem<int>(
                      value: null,
                      child: Text('No Department'),
                    ),
                    ...departments.map(
                      (department) => DropdownMenuItem<int>(
                        value: _id(department),
                        child: Text(department['name'].toString()),
                      ),
                    ),
                  ],
                  onChanged: (value) {
                    refreshDialog(() => departmentId = value);
                  },
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, false),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: () => Navigator.pop(dialogContext, true),
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );

    if (confirmed != true) {
      name.dispose();
      price.dispose();
      duration.dispose();
      description.dispose();
      return;
    }

    final amount = double.tryParse(price.text.trim());
    final minutes = int.tryParse(duration.text.trim());

    if (name.text.trim().isEmpty ||
        amount == null ||
        amount < 0 ||
        minutes == null ||
        minutes <= 0) {
      _message('Enter a valid name, price and duration.');
      name.dispose();
      price.dispose();
      duration.dispose();
      description.dispose();
      return;
    }

    try {
      if (service == null) {
        await WorkshopService.createService(
          branchId,
          name: name.text.trim(),
          description: description.text.trim(),
          price: amount,
          estimatedDurationMinutes: minutes,
          departmentId: departmentId,
        );
        _message('Service added successfully.');
      } else {
        await WorkshopService.updateService(_id(service), {
          'name': name.text.trim(),
          'description': description.text.trim(),
          'price': amount,
          'estimated_duration_minutes': minutes,
          'department': departmentId,
        });
        _message('Service updated successfully.');
      }

      await _loadBranchData();
    } catch (e) {
      _message('Could not save service: $e');
    } finally {
      name.dispose();
      price.dispose();
      duration.dispose();
      description.dispose();
    }
  }

  Future<void> _toggleService(Map<String, dynamic> service, bool active) async {
    try {
      await WorkshopService.updateService(_id(service), {'is_active': active});

      await _loadBranchData();
      _message(active ? 'Service activated.' : 'Service deactivated.');
    } catch (e) {
      _message('Could not update service: $e');
    }
  }

  Future<void> _deleteService(Map<String, dynamic> service) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete Service'),
        content: Text('Are you sure you want to remove ${service['name']}?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete', style: TextStyle(color: Colors.red)),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    try {
      await WorkshopService.deleteService(_id(service));
      await _loadBranchData();
      _message('Service removed.');
    } catch (e) {
      _message('Could not delete service: $e');
    }
  }

  // ------------------------------------------------------------
  // WORKSHOP PROFILE EDITING
  // ------------------------------------------------------------

  Future<void> _editWorkshop() async {
    if (selectedWorkshop == null) return;

    final name = TextEditingController(
      text: selectedWorkshop!['name']?.toString() ?? '',
    );
    final email = TextEditingController(
      text: selectedWorkshop!['email']?.toString() ?? '',
    );
    final phone = TextEditingController(
      text: selectedWorkshop!['phone']?.toString() ?? '',
    );
    final description = TextEditingController(
      text: selectedWorkshop!['description']?.toString() ?? '',
    );

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Workshop Information'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                decoration: const InputDecoration(labelText: 'Name'),
              ),
              TextField(
                controller: email,
                decoration: const InputDecoration(labelText: 'Email'),
              ),
              TextField(
                controller: phone,
                decoration: const InputDecoration(labelText: 'Phone'),
              ),
              TextField(
                controller: description,
                decoration: const InputDecoration(labelText: 'Description'),
                maxLines: 3,
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Save'),
          ),
        ],
      ),
    );

    if (confirmed == true && name.text.trim().isNotEmpty) {
      try {
        await WorkshopService.updateWorkshop(workshopId, {
          'name': name.text.trim(),
          'email': email.text.trim(),
          'phone': phone.text.trim(),
          'description': description.text.trim(),
        });
        await _loadWorkshopData();
        _message('Workshop information updated.');
      } catch (e) {
        _message('Could not update workshop: $e');
      }
    }

    name.dispose();
    email.dispose();
    phone.dispose();
    description.dispose();
  }

  Future<void> _editBranch() async {
    if (selectedBranch == null) return;

    final name = TextEditingController(
      text: selectedBranch!['name']?.toString() ?? '',
    );
    final address = TextEditingController(
      text: selectedBranch!['address']?.toString() ?? '',
    );
    final city = TextEditingController(
      text: selectedBranch!['city']?.toString() ?? '',
    );
    final phone = TextEditingController(
      text: selectedBranch!['phone']?.toString() ?? '',
    );
    final email = TextEditingController(
      text: selectedBranch!['email']?.toString() ?? '',
    );

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Branch Information'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                decoration: const InputDecoration(labelText: 'Branch Name'),
              ),
              TextField(
                controller: address,
                decoration: const InputDecoration(labelText: 'Address'),
              ),
              TextField(
                controller: city,
                decoration: const InputDecoration(labelText: 'City'),
              ),
              TextField(
                controller: phone,
                decoration: const InputDecoration(labelText: 'Phone'),
              ),
              TextField(
                controller: email,
                decoration: const InputDecoration(labelText: 'Email'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Save'),
          ),
        ],
      ),
    );

    if (confirmed == true &&
        name.text.trim().isNotEmpty &&
        address.text.trim().isNotEmpty &&
        city.text.trim().isNotEmpty) {
      try {
        await WorkshopService.updateBranch(branchId, {
          'name': name.text.trim(),
          'address': address.text.trim(),
          'city': city.text.trim(),
          'phone': phone.text.trim(),
          'email': email.text.trim(),
        });
        await _loadWorkshopData();
        _message('Branch information updated.');
      } catch (e) {
        _message('Could not update branch: $e');
      }
    }

    name.dispose();
    address.dispose();
    city.dispose();
    phone.dispose();
    email.dispose();
  }

  // ------------------------------------------------------------
  // LOGOUT
  // ------------------------------------------------------------

  Future<void> _confirmLogout() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Log Out'),
        content: const Text(
          'Are you sure you want to log out of your workshop account?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Log Out', style: TextStyle(color: Colors.red)),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    try {
      await AuthService.logout();
      if (!mounted) return;
      Navigator.of(context).pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => const LoginScreen()),
        (route) => false,
      );
    } catch (e) {
      _message('Logout failed: $e');
    }
  }

  // ------------------------------------------------------------
  // BUILD
  // ------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    final pages = [
      _buildHome(),
      _buildBookingsPage(),
      _buildJobsPage(),
      _buildServicesPage(),
      _chatTabVisited ? const WorkshopChatScreen() : const SizedBox.shrink(),
      _buildProfilePage(),
    ];

    return Scaffold(
      backgroundColor: workshopBackground,
      appBar: AppBar(
        backgroundColor: Colors.white,
        elevation: 0,
        automaticallyImplyLeading: false,
        title: const Row(
          children: [
            Icon(Icons.storefront, color: workshopBlue),
            SizedBox(width: 8),
            Expanded(
              child: Text(
                'Smart Auto Care',
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: workshopNavy,
                  fontWeight: FontWeight.bold,
                  fontSize: 18,
                ),
              ),
            ),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(
              Icons.notifications_none_rounded,
              color: workshopNavy,
            ),
            tooltip: 'Notifications',
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (context) => const NotificationsScreen(),
                ),
              );
            },
          ),
          IconButton(
            icon: const Icon(Icons.refresh, color: workshopNavy),
            onPressed: _loadWorkshopData,
            tooltip: 'Refresh',
          ),
          PopupMenuButton<String>(
            tooltip: 'More actions',
            icon: const Icon(Icons.more_vert_rounded, color: workshopNavy),
            onSelected: (value) {
              switch (value) {
                case 'invoices':
                  _openInvoices();
                  break;
                case 'assistance':
                  _openRoadsideAssistance();
                  break;
                case 'branch_apps':
                  _openBranchApplications();
                  break;
                case 'manager_invites':
                  _openBranchManagerInvites();
                  break;
                case 'qr':
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (context) => const WebsiteQrScannerScreen(),
                    ),
                  );
                  break;
              }
            },
            itemBuilder: (context) => const [
              PopupMenuItem(
                value: 'invoices',
                child: ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(
                    Icons.receipt_long_outlined,
                    color: workshopBlue,
                  ),
                  title: Text('Branch Invoices'),
                ),
              ),
              PopupMenuItem(
                value: 'assistance',
                child: ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(Icons.sos_rounded, color: workshopBlue),
                  title: Text('Roadside Assistance'),
                ),
              ),
              PopupMenuItem(
                value: 'branch_apps',
                child: ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(
                    Icons.add_business_outlined,
                    color: workshopBlue,
                  ),
                  title: Text('Branch Applications'),
                ),
              ),
              PopupMenuItem(
                value: 'manager_invites',
                child: ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(
                    Icons.person_add_alt_1_outlined,
                    color: workshopBlue,
                  ),
                  title: Text('Branch Manager Invites'),
                ),
              ),
              PopupMenuItem(
                value: 'qr',
                child: ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(Icons.qr_code_scanner, color: workshopBlue),
                  title: Text('Website QR Login'),
                ),
              ),
            ],
          ),
        ],
      ),
      body: SafeArea(
        child: _isLoading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
            ? _errorView()
            : IndexedStack(index: _selectedIndex, children: pages),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        backgroundColor: Colors.white,
        indicatorColor: const Color(0xFFE7F0FF),
        onDestinationSelected: (index) {
          setState(() {
            _selectedIndex = index;
            if (index == 4) _chatTabVisited = true;
          });
        },
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), label: 'Home'),
          NavigationDestination(
            icon: Icon(Icons.calendar_month_outlined),
            label: 'Bookings',
          ),
          NavigationDestination(icon: Icon(Icons.work_outline), label: 'Jobs'),
          NavigationDestination(
            icon: Icon(Icons.build_outlined),
            label: 'Services',
          ),
          NavigationDestination(
            icon: Icon(Icons.chat_bubble_outline_rounded),
            label: 'Chat',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline),
            label: 'Profile',
          ),
        ],
      ),
    );
  }

  Widget _errorView() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(25),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.cloud_off, size: 50, color: Colors.red),
            const SizedBox(height: 15),
            const Text(
              'Could not load workshop data',
              style: TextStyle(
                fontSize: 19,
                fontWeight: FontWeight.bold,
                color: workshopNavy,
              ),
            ),
            const SizedBox(height: 10),
            Text(_error ?? '', textAlign: TextAlign.center),
            const SizedBox(height: 18),
            ElevatedButton(
              onPressed: _loadWorkshopData,
              child: const Text('Try Again'),
            ),
          ],
        ),
      ),
    );
  }

  // ------------------------------------------------------------
  // HOME
  // ------------------------------------------------------------

  Widget _buildHome() {
    if (selectedWorkshop == null) {
      return _pageLayout(
        child: Column(
          children: [
            const SizedBox(height: 50),
            const Icon(Icons.storefront, size: 75, color: workshopBlue),
            const SizedBox(height: 18),
            const Text(
              'Welcome, Workshop Owner!',
              style: TextStyle(
                fontSize: 23,
                fontWeight: FontWeight.bold,
                color: workshopNavy,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 10),
            const Text(
              'You have not created a workshop yet. Create your workshop to get started.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.blueGrey),
            ),
            const SizedBox(height: 22),
            ElevatedButton.icon(
              onPressed: _createWorkshop,
              icon: const Icon(Icons.add),
              label: const Text('Create Workshop'),
              style: _primaryButtonStyle,
            ),
          ],
        ),
      );
    }

    return _pageLayout(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildSuspensionBanner(),
          const Text(
            'Welcome, Workshop Owner!',
            style: TextStyle(
              fontSize: 24,
              fontWeight: FontWeight.bold,
              color: workshopNavy,
            ),
          ),
          const SizedBox(height: 7),
          const Text(
            'Manage your workshop and services.',
            style: TextStyle(color: Colors.blueGrey),
          ),
          const SizedBox(height: 22),
          _selectionCard(),
          const SizedBox(height: 22),
          const Text('Workshop Overview', style: _headingStyle),
          const SizedBox(height: 13),
          GridView.count(
            crossAxisCount: MediaQuery.of(context).size.width > 650 ? 3 : 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            crossAxisSpacing: 12,
            mainAxisSpacing: 12,
            childAspectRatio: 1.45,
            children: [
              _statCard(
                'Workshops',
                workshops.length.toString(),
                Icons.storefront,
              ),
              _statCard(
                'Branches',
                branches.length.toString(),
                Icons.location_on_outlined,
              ),
              _statCard(
                'Active Services',
                services.where((s) => s['is_active'] == true).length.toString(),
                Icons.build_outlined,
              ),
            ],
          ),
          const SizedBox(height: 24),
          const Text('Branch Services', style: _headingStyle),
          const SizedBox(height: 12),
          if (selectedBranch == null)
            _emptyCard(
              Icons.add_business,
              'No branch created',
              'Add a branch to start managing services.',
            )
          else if (services.isEmpty)
            _emptyCard(
              Icons.build_outlined,
              'No services yet',
              'Add services from the Services tab.',
            )
          else
            ...services.take(3).map(_serviceSummaryCard),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: () => setState(() => _selectedIndex = 3),
            icon: const Icon(Icons.build),
            label: const Text('Manage Services'),
          ),
        ],
      ),
    );
  }

  Widget _selectionCard() {
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Select Workshop', style: _headingStyle),
          const SizedBox(height: 10),
          DropdownButtonFormField<int>(
            initialValue: _id(selectedWorkshop!),
            isExpanded: true,
            decoration: const InputDecoration(
              border: OutlineInputBorder(),
              labelText: 'Workshop',
            ),
            items: workshops.map((item) {
              return DropdownMenuItem<int>(
                value: _id(item),
                child: Text(item['name'].toString()),
              );
            }).toList(),
            onChanged: (value) {
              if (value != null) _selectWorkshop(value);
            },
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              const Expanded(
                child: Text('Select Branch', style: _headingStyle),
              ),
              TextButton.icon(
                onPressed: _createBranch,
                icon: const Icon(Icons.add),
                label: const Text('Add Branch'),
              ),
            ],
          ),
          if (branches.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 12),
              child: Text(
                'No branches available. Add your first branch.',
                style: TextStyle(color: Colors.blueGrey),
              ),
            )
          else
            DropdownButtonFormField<int>(
              initialValue: _id(selectedBranch!),
              isExpanded: true,
              decoration: const InputDecoration(
                border: OutlineInputBorder(),
                labelText: 'Branch',
              ),
              items: branches.map((item) {
                return DropdownMenuItem<int>(
                  value: _id(item),
                  child: Text(item['name'].toString()),
                );
              }).toList(),
              onChanged: (value) {
                if (value != null) _selectBranch(value);
              },
            ),
          if (selectedBranch != null) ...[
            const SizedBox(height: 10),
            Text(
              '${selectedBranch!['address'] ?? ''}, ${selectedBranch!['city'] ?? ''}',
              style: const TextStyle(color: Colors.blueGrey),
            ),
          ],
        ],
      ),
    );
  }

  Widget _serviceSummaryCard(Map<String, dynamic> service) {
    return _card(
      margin: const EdgeInsets.only(bottom: 10),
      child: ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const CircleAvatar(
          backgroundColor: Color(0xFFEAF3FF),
          child: Icon(Icons.build, color: workshopBlue),
        ),
        title: Text(
          service['name'].toString(),
          style: const TextStyle(
            fontWeight: FontWeight.bold,
            color: workshopNavy,
          ),
        ),
        subtitle: Text('PKR ${service['price']}'),
        trailing: _statusBadge(
          service['is_active'] == true ? 'Active' : 'Inactive',
        ),
      ),
    );
  }

  Widget _statCard(String title, String value, IconData icon) {
    return _card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(icon, color: workshopBlue, size: 25),
          const SizedBox(height: 10),
          Text(
            value,
            style: const TextStyle(
              fontSize: 25,
              fontWeight: FontWeight.bold,
              color: workshopNavy,
            ),
          ),
          Text(
            title,
            style: const TextStyle(fontSize: 12, color: Colors.blueGrey),
          ),
        ],
      ),
    );
  }

  // ------------------------------------------------------------
  // BOOKINGS AND JOBS
  // ------------------------------------------------------------

  Widget _buildBookingsPage() {
    return _pageLayout(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text('Customer Bookings', style: _headingStyle),
              ),
              IconButton(
                tooltip: 'Refresh bookings',
                onPressed: _isAppointmentsLoading ? null : _loadAppointments,
                icon: const Icon(Icons.refresh, color: workshopBlue),
              ),
            ],
          ),
          const SizedBox(height: 8),
          if (selectedBranch != null)
            Text(
              'Branch: ${selectedBranch!['name'] ?? 'Selected branch'}',
              style: const TextStyle(color: Colors.blueGrey),
            ),
          const SizedBox(height: 14),
          if (selectedBranch == null)
            _emptyCard(
              Icons.store_outlined,
              'No branch selected',
              'Create or select a workshop branch to view its bookings.',
            )
          else if (_isAppointmentsLoading)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(28),
                child: CircularProgressIndicator(),
              ),
            )
          else if (_appointmentsError != null)
            _card(
              child: Column(
                children: [
                  const Icon(Icons.cloud_off, color: Colors.red, size: 38),
                  const SizedBox(height: 10),
                  const Text(
                    'Could not load bookings',
                    style: TextStyle(
                      fontWeight: FontWeight.bold,
                      color: workshopNavy,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    _appointmentsError!,
                    textAlign: TextAlign.center,
                    style: const TextStyle(color: Colors.blueGrey),
                  ),
                  const SizedBox(height: 12),
                  ElevatedButton.icon(
                    onPressed: _loadAppointments,
                    icon: const Icon(Icons.refresh),
                    label: const Text('Try Again'),
                  ),
                ],
              ),
            )
          else if (_appointments.isEmpty)
            _emptyCard(
              Icons.calendar_month_outlined,
              'No bookings yet',
              'Customer appointment requests for this branch will appear here.',
            )
          else ...[
            Text(
              '${_appointments.length} booking(s)',
              style: const TextStyle(
                color: Colors.blueGrey,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 10),
            ..._appointments.map(_bookingCard),
          ],
        ],
      ),
    );
  }

  Widget _bookingCard(Map<String, dynamic> appointment) {
    final vehicle = appointment['vehicle_details'] is Map
        ? Map<String, dynamic>.from(appointment['vehicle_details'] as Map)
        : <String, dynamic>{};
    final status =
        appointment['status_display']?.toString() ??
        appointment['status']?.toString() ??
        'Unknown';
    final rawStatus = appointment['status']?.toString().toUpperCase() ?? '';
    final appointmentId = int.tryParse(appointment['id']?.toString() ?? '');
    final canCreateJob =
        (rawStatus == 'CONFIRMED' || rawStatus == 'IN_PROGRESS') &&
        appointmentId != null;
    final hasRepairJob =
        appointmentId != null &&
        _repairJobs.any(
          (job) => job['appointment']?.toString() == appointmentId.toString(),
        );
    final vehicleName = [vehicle['make'], vehicle['model']]
        .where((value) => value != null && value.toString().trim().isNotEmpty)
        .join(' ');
    final registration = vehicle['registration_number']?.toString() ?? '';
    final dateValue =
        appointment['scheduled_datetime'] ?? appointment['preferred_datetime'];
    final dateText = _formatAppointmentDate(dateValue);
    final vehicleText = [
      if (vehicleName.isNotEmpty) vehicleName,
      if (registration.isNotEmpty) registration,
    ].join(' • ');

    return _card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const CircleAvatar(
                backgroundColor: Color(0xFFEAF3FF),
                child: Icon(Icons.calendar_month, color: workshopBlue),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      appointment['customer_name']?.toString() ??
                          'Customer booking',
                      style: const TextStyle(
                        fontWeight: FontWeight.bold,
                        color: workshopNavy,
                        fontSize: 16,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      appointment['service_name']?.toString() ??
                          'Service not specified',
                      style: const TextStyle(color: Colors.blueGrey),
                    ),
                  ],
                ),
              ),
              _appointmentStatusBadge(status),
            ],
          ),
          const Divider(height: 22),
          _bookingInfoRow(
            Icons.directions_car,
            vehicleText.isEmpty ? 'Vehicle details unavailable' : vehicleText,
          ),
          const SizedBox(height: 8),
          _bookingInfoRow(Icons.access_time, dateText),
          const SizedBox(height: 8),
          _bookingInfoRow(
            Icons.store,
            appointment['branch_name']?.toString() ?? 'Branch not specified',
          ),
          if ((appointment['customer_notes']?.toString() ?? '').isNotEmpty) ...[
            const SizedBox(height: 8),
            _bookingInfoRow(
              Icons.notes,
              appointment['customer_notes'].toString(),
            ),
          ],
          if (appointmentId != null) ...[
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (rawStatus == 'PENDING' ||
                    rawStatus == 'ALTERNATIVE_PROPOSED' ||
                    rawStatus == 'CUSTOMER_RESPONSE_REQUIRED') ...[
                  ElevatedButton.icon(
                    onPressed: () async {
                      final ok = await BookingActionsHelper.confirmBooking(
                        context,
                        appointmentId,
                      );
                      if (ok && mounted) await _loadAppointments();
                    },
                    style: ElevatedButton.styleFrom(
                      backgroundColor: Colors.green,
                      foregroundColor: Colors.white,
                    ),
                    icon: const Icon(Icons.check_rounded, size: 17),
                    label: const Text('Confirm'),
                  ),
                  OutlinedButton.icon(
                    onPressed: () async {
                      final ok = await BookingActionsHelper.proposeAlternative(
                        context,
                        appointmentId,
                      );
                      if (ok && mounted) await _loadAppointments();
                    },
                    icon: const Icon(Icons.schedule_rounded, size: 17),
                    label: const Text('Reschedule'),
                  ),
                  OutlinedButton.icon(
                    onPressed: () async {
                      final ok = await BookingActionsHelper.rejectBooking(
                        context,
                        appointmentId,
                      );
                      if (ok && mounted) await _loadAppointments();
                    },
                    style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.red,
                    ),
                    icon: const Icon(Icons.close_rounded, size: 17),
                    label: const Text('Reject'),
                  ),
                ],
                if ((rawStatus == 'CONFIRMED' || rawStatus == 'IN_PROGRESS') &&
                    selectedBranch != null)
                  OutlinedButton.icon(
                    onPressed: () async {
                      final branchId =
                          int.tryParse(
                            appointment['branch']?.toString() ?? '',
                          ) ??
                          int.tryParse(selectedBranch!['id']?.toString() ?? '');
                      if (branchId == null) return;
                      final ok = await BookingActionsHelper.assignMechanic(
                        context,
                        appointmentId: appointmentId,
                        branchId: branchId,
                      );
                      if (ok && mounted) await _loadAppointments();
                    },
                    icon: const Icon(Icons.engineering_outlined, size: 17),
                    label: const Text('Assign Mechanic'),
                  ),
                if (rawStatus == 'CONFIRMED')
                  OutlinedButton.icon(
                    onPressed: () async {
                      try {
                        await AppointmentService.startAppointment(
                          appointmentId,
                        );
                        if (mounted) {
                          _message('Appointment started.');
                          await _loadAppointments();
                        }
                      } catch (e) {
                        _message('Unable to start appointment: $e');
                      }
                    },
                    icon: const Icon(Icons.play_arrow_rounded, size: 17),
                    label: const Text('Start'),
                  ),
                if (rawStatus == 'IN_PROGRESS')
                  OutlinedButton.icon(
                    onPressed: () async {
                      try {
                        await AppointmentService.completeAppointment(
                          appointmentId,
                        );
                        if (mounted) {
                          _message('Appointment completed.');
                          await _loadAppointments();
                        }
                      } catch (e) {
                        _message('Unable to complete appointment: $e');
                      }
                    },
                    icon: const Icon(Icons.done_all_rounded, size: 17),
                    label: const Text('Complete'),
                  ),
                if (rawStatus != 'COMPLETED' &&
                    rawStatus != 'CANCELLED' &&
                    rawStatus != 'REJECTED')
                  TextButton(
                    onPressed: () async {
                      final ok = await BookingActionsHelper.cancelBooking(
                        context,
                        appointmentId,
                      );
                      if (ok && mounted) await _loadAppointments();
                    },
                    style: TextButton.styleFrom(foregroundColor: Colors.red),
                    child: const Text('Cancel'),
                  ),
                if (canCreateJob && !hasRepairJob)
                  OutlinedButton.icon(
                    onPressed: () =>
                        _createRepairJobFromAppointment(appointment),
                    icon: const Icon(Icons.add_task, size: 18),
                    label: const Text('Create Job'),
                  ),
              ],
            ),
            if (canCreateJob && hasRepairJob) ...[
              const SizedBox(height: 8),
              const Row(
                children: [
                  Icon(Icons.check_circle, color: Colors.green, size: 17),
                  SizedBox(width: 7),
                  Text(
                    'Repair job already created',
                    style: TextStyle(
                      color: Colors.green,
                      fontWeight: FontWeight.w600,
                      fontSize: 12,
                    ),
                  ),
                ],
              ),
            ],
          ],
        ],
      ),
    );
  }

  Widget _bookingInfoRow(IconData icon, String value) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 17, color: Colors.blueGrey),
        const SizedBox(width: 9),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(fontSize: 13, color: Colors.blueGrey),
          ),
        ),
      ],
    );
  }

  Widget _appointmentStatusBadge(String status) {
    final normalized = status.toUpperCase();
    final Color color = normalized.contains('CONFIRM')
        ? Colors.green
        : normalized.contains('PENDING')
        ? Colors.orange
        : normalized.contains('REJECT') || normalized.contains('CANCEL')
        ? Colors.red
        : normalized.contains('PROGRESS')
        ? Colors.blue
        : Colors.blueGrey;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.10),
        borderRadius: BorderRadius.circular(18),
      ),
      child: Text(
        status,
        style: TextStyle(
          color: color,
          fontSize: 10,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }

  String _formatAppointmentDate(dynamic value) {
    if (value == null || value.toString().isEmpty) {
      return 'Date/time not specified';
    }
    final parsed = DateTime.tryParse(value.toString());
    if (parsed == null) return value.toString();
    final local = parsed.toLocal();
    final date =
        '${local.day.toString().padLeft(2, '0')}/'
        '${local.month.toString().padLeft(2, '0')}/${local.year}';
    final hour = local.hour % 12 == 0 ? 12 : local.hour % 12;
    final minute = local.minute.toString().padLeft(2, '0');
    final period = local.hour >= 12 ? 'PM' : 'AM';
    return '$date • $hour:$minute $period';
  }

  Future<void> _createRepairJobFromAppointment(
    Map<String, dynamic> appointment,
  ) async {
    final appointmentId = int.tryParse(appointment['id']?.toString() ?? '');
    if (appointmentId == null) {
      _message('This booking has an invalid appointment ID.');
      return;
    }

    final alreadyCreated = _repairJobs.any(
      (job) => job['appointment']?.toString() == appointmentId.toString(),
    );
    if (alreadyCreated) {
      _message('A repair job already exists for this booking.');
      return;
    }

    final concernController = TextEditingController(
      text: appointment['customer_notes']?.toString() ?? '',
    );

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Create Repair Job'),
        content: TextField(
          controller: concernController,
          maxLines: 3,
          decoration: const InputDecoration(
            labelText: 'Customer Concern',
            hintText: 'Describe the issue reported by the customer',
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Create Job'),
          ),
        ],
      ),
    );

    if (confirmed != true) {
      concernController.dispose();
      return;
    }

    try {
      await RepairService.createRepairJob(
        appointmentId: appointmentId,
        customerConcern: concernController.text.trim(),
      );

      if (!mounted) return;

      _message('Repair job created successfully.');
      await Future.wait([_loadRepairJobs(), _loadAppointments()]);
    } catch (e) {
      if (mounted) {
        _message('Could not create repair job: $e');
      }
    } finally {
      concernController.dispose();
    }
  }

  List<String> _allowedNextRepairStatuses(String currentStatus) {
    switch (currentStatus.toUpperCase()) {
      case 'VEHICLE_RECEIVED':
        return [
          'INSPECTION',
          'AWAITING_CUSTOMER_APPROVAL',
          'IN_PROGRESS',
          'CANCELLED',
        ];
      case 'INSPECTION':
        return [
          'AWAITING_CUSTOMER_APPROVAL',
          'AWAITING_PARTS',
          'IN_PROGRESS',
          'CANCELLED',
        ];
      case 'AWAITING_CUSTOMER_APPROVAL':
        return ['IN_PROGRESS', 'AWAITING_PARTS', 'CANCELLED'];
      case 'AWAITING_PARTS':
        return ['IN_PROGRESS', 'CANCELLED'];
      case 'IN_PROGRESS':
        return ['AWAITING_PARTS', 'QUALITY_CHECK', 'CANCELLED'];
      case 'QUALITY_CHECK':
        return ['IN_PROGRESS', 'COMPLETED'];
      default:
        return [];
    }
  }

  String _repairStatusLabel(String status) {
    return status
        .toLowerCase()
        .split('_')
        .map(
          (part) => part.isEmpty
              ? part
              : '${part[0].toUpperCase()}${part.substring(1)}',
        )
        .join(' ');
  }

  Widget _repairStatusBadge(String status) {
    final normalized = status.toUpperCase();

    final Color color;
    switch (normalized) {
      case 'COMPLETED':
        color = Colors.green;
        break;
      case 'CANCELLED':
        color = Colors.red;
        break;
      case 'IN_PROGRESS':
      case 'QUALITY_CHECK':
        color = Colors.blue;
        break;
      case 'AWAITING_CUSTOMER_APPROVAL':
      case 'AWAITING_PARTS':
        color = Colors.orange;
        break;
      default:
        color = Colors.blueGrey;
    }

    return Container(
      constraints: const BoxConstraints(maxWidth: 145),
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.10),
        borderRadius: BorderRadius.circular(18),
      ),
      child: Text(
        _repairStatusLabel(status),
        textAlign: TextAlign.center,
        style: TextStyle(
          color: color,
          fontSize: 10,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }

  Future<void> _changeRepairJobStatus(
    Map<String, dynamic> job,
    String nextStatus,
  ) async {
    final repairId = int.tryParse(job['id']?.toString() ?? '');
    if (repairId == null) {
      _message('This repair job has an invalid ID.');
      return;
    }

    final noteController = TextEditingController();
    final mileageController = TextEditingController();
    final isCompleting = nextStatus.toUpperCase() == 'COMPLETED';

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text('Update Job: ${_repairStatusLabel(nextStatus)}'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (isCompleting) ...[
              TextField(
                controller: mileageController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Current Service Mileage (km, optional)',
                  hintText: 'e.g. 50500',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 12),
            ],
            TextField(
              controller: noteController,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Update note (optional)',
                border: OutlineInputBorder(),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Update'),
          ),
        ],
      ),
    );

    if (confirmed != true) {
      noteController.dispose();
      mileageController.dispose();
      return;
    }

    int? parsedMileage;
    if (isCompleting && mileageController.text.trim().isNotEmpty) {
      parsedMileage = int.tryParse(mileageController.text.trim());
      if (parsedMileage == null || parsedMileage < 0) {
        noteController.dispose();
        mileageController.dispose();
        _message('Please enter a valid non-negative mileage (km).');
        return;
      }
    }

    try {
      await RepairService.updateRepairStatus(
        repairId: repairId,
        status: nextStatus,
        note: noteController.text.trim(),
        mileage: parsedMileage,
      );

      if (!mounted) return;

      _message('Job status updated.');
      await _loadRepairJobs();
    } catch (e) {
      if (mounted) {
        _message('Could not update job status: $e');
      }
    } finally {
      noteController.dispose();
      mileageController.dispose();
    }
  }

  Widget _repairJobCard(Map<String, dynamic> job) {
    final status = job['status']?.toString() ?? 'UNKNOWN';
    final nextStatuses = _allowedNextRepairStatuses(status);
    final vehicleName =
        job['vehicle_name']?.toString() ?? 'Vehicle details unavailable';
    final registration = job['registration_number']?.toString() ?? '';
    final vehicleText = registration.isEmpty
        ? vehicleName
        : '$vehicleName • $registration';
    final jobNumber = job['job_number']?.toString() ?? 'Job #${job['id']}';
    final customer = job['customer_name']?.toString() ?? 'Customer';
    final mechanic = job['mechanic_name']?.toString() ?? 'Not assigned';
    final receivedAt = _formatAppointmentDate(job['received_at']);
    final concern = job['customer_concern']?.toString() ?? '';

    return _card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const CircleAvatar(
                backgroundColor: Color(0xFFEAF3FF),
                child: Icon(Icons.build_circle_outlined, color: workshopBlue),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      jobNumber,
                      style: const TextStyle(
                        fontWeight: FontWeight.bold,
                        color: workshopNavy,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      customer,
                      style: const TextStyle(color: Colors.blueGrey),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 6),
              _repairStatusBadge(status),
            ],
          ),
          const Divider(height: 22),
          _bookingInfoRow(Icons.directions_car, vehicleText),
          const SizedBox(height: 8),
          _bookingInfoRow(Icons.person_outline, 'Mechanic: $mechanic'),
          const SizedBox(height: 8),
          _bookingInfoRow(Icons.access_time, 'Received: $receivedAt'),
          if (concern.trim().isNotEmpty) ...[
            const SizedBox(height: 8),
            _bookingInfoRow(Icons.notes, concern),
          ],
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              TextButton.icon(
                onPressed: () {
                  final repairId = int.tryParse(job['id']?.toString() ?? '');
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => MechanicJobDetailsScreen(
                        repairId: repairId,
                        jobId: jobNumber,
                        customerName: customer,
                        vehicle: vehicleName,
                        registrationNumber: registration,
                        description: concern,
                        bookingDate: receivedAt,
                        workshopName: selectedBranch?['name']?.toString(),
                        status: status,
                      ),
                    ),
                  ).then((_) {
                    if (mounted) _loadRepairJobs();
                  });
                },
                icon: const Icon(Icons.open_in_new_rounded, size: 17),
                label: const Text('Details & Inspections'),
              ),
              if (nextStatuses.isNotEmpty) ...[
                const SizedBox(width: 8),
                PopupMenuButton<String>(
                  tooltip: 'Update job status',
                  onSelected: (value) => _changeRepairJobStatus(job, value),
                  itemBuilder: (context) => nextStatuses
                      .map(
                        (value) => PopupMenuItem<String>(
                          value: value,
                          child: Text(_repairStatusLabel(value)),
                        ),
                      )
                      .toList(),
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 9,
                    ),
                    decoration: BoxDecoration(
                      border: Border.all(color: workshopBlue),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.sync, size: 18, color: workshopBlue),
                        SizedBox(width: 7),
                        Text(
                          'Update Status',
                          style: TextStyle(color: workshopBlue),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildJobsPage() {
    return _pageLayout(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text('Workshop Jobs', style: _headingStyle),
              ),
              IconButton(
                tooltip: 'Refresh jobs',
                onPressed: _isRepairJobsLoading ? null : _loadRepairJobs,
                icon: const Icon(Icons.refresh, color: workshopBlue),
              ),
            ],
          ),
          const SizedBox(height: 8),
          if (selectedBranch != null)
            Text(
              'Branch: ${selectedBranch!['name'] ?? 'Selected branch'}',
              style: const TextStyle(color: Colors.blueGrey),
            ),
          const SizedBox(height: 14),
          if (selectedBranch == null)
            _emptyCard(
              Icons.store_outlined,
              'No branch selected',
              'Create or select a workshop branch to view its repair jobs.',
            )
          else if (_isRepairJobsLoading)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(28),
                child: CircularProgressIndicator(),
              ),
            )
          else if (_repairJobsError != null)
            _card(
              child: Column(
                children: [
                  const Icon(Icons.cloud_off, color: Colors.red, size: 38),
                  const SizedBox(height: 10),
                  const Text(
                    'Could not load repair jobs',
                    style: TextStyle(
                      fontWeight: FontWeight.bold,
                      color: workshopNavy,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    _repairJobsError!,
                    textAlign: TextAlign.center,
                    style: const TextStyle(color: Colors.blueGrey),
                  ),
                  const SizedBox(height: 12),
                  ElevatedButton.icon(
                    onPressed: _loadRepairJobs,
                    icon: const Icon(Icons.refresh),
                    label: const Text('Try Again'),
                  ),
                ],
              ),
            )
          else if (_repairJobs.isEmpty)
            _emptyCard(
              Icons.work_outline,
              'No repair jobs yet',
              'Create a job from a confirmed customer booking in the Bookings tab.',
            )
          else ...[
            Text(
              '${_repairJobs.length} job(s)',
              style: const TextStyle(
                color: Colors.blueGrey,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 10),
            ..._repairJobs.map(_repairJobCard),
          ],
        ],
      ),
    );
  }

  // ------------------------------------------------------------
  // SERVICES PAGE
  // ------------------------------------------------------------

  Widget _buildServicesPage() {
    return _pageLayout(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text('Workshop Services', style: _headingStyle),
              ),
              ElevatedButton.icon(
                onPressed: selectedBranch == null
                    ? null
                    : () => _showServiceEditor(),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add'),
                style: _primaryButtonStyle,
              ),
            ],
          ),
          const SizedBox(height: 8),
          const Text(
            'Manage the services and prices offered by your selected branch.',
            style: TextStyle(color: Colors.blueGrey),
          ),
          const SizedBox(height: 16),
          if (selectedBranch != null) ...[
            Card(
              color: Colors.white,
              elevation: 0,
              margin: const EdgeInsets.only(bottom: 18),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(16),
                side: const BorderSide(color: Color(0xFFE3EAF3)),
              ),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'Branch Departments',
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: workshopNavy,
                          ),
                        ),
                        TextButton.icon(
                          onPressed: () => _showDepartmentEditor(),
                          icon: const Icon(Icons.add, size: 18),
                          label: const Text('Add'),
                        ),
                      ],
                    ),
                    if (departments.isEmpty)
                      const Text(
                        'No departments yet. Add departments to organize branch services.',
                        style: TextStyle(color: Colors.blueGrey, fontSize: 13),
                      )
                    else
                      ...departments.map((dept) {
                        return ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          title: Text(
                            dept['name']?.toString() ?? 'Department',
                            style: const TextStyle(
                              fontWeight: FontWeight.w600,
                              color: workshopNavy,
                            ),
                          ),
                          subtitle:
                              (dept['description']?.toString().isNotEmpty ??
                                  false)
                              ? Text(dept['description'].toString())
                              : null,
                          trailing: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              IconButton(
                                tooltip: 'Edit department',
                                icon: const Icon(
                                  Icons.edit_outlined,
                                  size: 18,
                                  color: workshopBlue,
                                ),
                                onPressed: () =>
                                    _showDepartmentEditor(existing: dept),
                              ),
                              IconButton(
                                tooltip: 'Delete department',
                                icon: const Icon(
                                  Icons.delete_outline,
                                  size: 18,
                                  color: Colors.red,
                                ),
                                onPressed: () => _deleteDepartment(dept),
                              ),
                            ],
                          ),
                        );
                      }),
                  ],
                ),
              ),
            ),
          ],
          if (selectedBranch == null)
            _emptyCard(
              Icons.location_on_outlined,
              'Select a branch first',
              'Open Home and create or select a branch before managing services.',
            )
          else if (services.isEmpty)
            _emptyCard(
              Icons.build_outlined,
              'No services available',
              'Use Add to create your first service.',
            )
          else
            ...services.map(_buildServiceCard),
        ],
      ),
    );
  }

  Widget _buildServiceCard(Map<String, dynamic> service) {
    final active = service['is_active'] == true;
    final departmentId = service['department'];

    String departmentName = 'No department';

    for (final department in departments) {
      if (_id(department) == int.tryParse(departmentId?.toString() ?? '')) {
        departmentName = department['name'].toString();
        break;
      }
    }

    return _card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Row(
        children: [
          Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              color: const Color(0xFFEAF3FF),
              borderRadius: BorderRadius.circular(13),
            ),
            child: const Icon(Icons.build, color: workshopBlue),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  service['name'].toString(),
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    color: workshopNavy,
                  ),
                ),
                const SizedBox(height: 5),
                Text(
                  service['description']?.toString() ?? '',
                  style: const TextStyle(fontSize: 12, color: Colors.blueGrey),
                ),
                const SizedBox(height: 5),
                Text(
                  'PKR ${service['price']}',
                  style: const TextStyle(
                    color: workshopBlue,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                Text(
                  '${service['estimated_duration_minutes'] ?? '-'} minutes • $departmentName',
                  style: const TextStyle(fontSize: 11, color: Colors.blueGrey),
                ),
              ],
            ),
          ),
          Column(
            children: [
              Switch(
                value: active,
                activeThumbColor: workshopBlue,
                onChanged: (value) => _toggleService(service, value),
              ),
              PopupMenuButton<String>(
                onSelected: (choice) {
                  if (choice == 'edit') {
                    _showServiceEditor(service: service);
                  } else if (choice == 'delete') {
                    _deleteService(service);
                  }
                },
                itemBuilder: (context) => const [
                  PopupMenuItem(value: 'edit', child: Text('Edit')),
                  PopupMenuItem(value: 'delete', child: Text('Delete')),
                ],
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ------------------------------------------------------------
  // PROFILE
  // ------------------------------------------------------------

  Widget _buildProfilePage() {
    if (selectedWorkshop == null) {
      return _pageLayout(
        child: Column(
          children: [
            _emptyCard(
              Icons.storefront,
              'No workshop profile',
              'Create your workshop to manage its profile.',
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              height: 48,
              child: OutlinedButton.icon(
                onPressed: _confirmLogout,
                style: OutlinedButton.styleFrom(
                  foregroundColor: Colors.red,
                  side: const BorderSide(color: Colors.red),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                ),
                icon: const Icon(Icons.logout_rounded),
                label: const Text('Log Out'),
              ),
            ),
          ],
        ),
      );
    }

    return _pageLayout(
      child: Column(
        children: [
          const CircleAvatar(
            radius: 48,
            backgroundColor: Color(0xFFEAF3FF),
            child: Icon(Icons.storefront, color: workshopBlue, size: 52),
          ),
          const SizedBox(height: 15),
          Text(
            selectedWorkshop!['name'].toString(),
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 21,
              fontWeight: FontWeight.bold,
              color: workshopNavy,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            selectedWorkshop!['email']?.toString() ?? '',
            style: const TextStyle(color: Colors.blueGrey),
          ),
          const SizedBox(height: 25),
          _profileOption(
            Icons.store_outlined,
            'Edit Workshop Information',
            _editWorkshop,
          ),
          _profileOption(
            Icons.location_on_outlined,
            'Edit Selected Branch',
            selectedBranch == null ? null : _editBranch,
          ),
          _profileOption(
            Icons.access_time,
            'Manage Operating Hours',
            selectedBranch == null
                ? null
                : () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (context) => OperatingHoursScreen(
                          branchId: branchId,
                          branchName: selectedBranch!['name'].toString(),
                        ),
                      ),
                    );
                  },
          ),
          _profileOption(
            Icons.groups_outlined,
            'Manage Staff',
            selectedBranch == null
                ? null
                : () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (context) => StaffManagementScreen(
                          branchId: branchId,
                          branchName: selectedBranch!['name'].toString(),
                        ),
                      ),
                    );
                  },
          ),
          _profileOption(
            Icons.add_business_outlined,
            'Branch Registration Applications',
            _openBranchApplications,
          ),
          _profileOption(
            Icons.person_add_alt_1_outlined,
            'Branch Manager Invitations',
            selectedBranch == null ? null : _openBranchManagerInvites,
          ),
          _profileOption(
            Icons.receipt_long_outlined,
            'Branch Invoices & Billing',
            _openInvoices,
          ),
          _profileOption(
            Icons.star_outline_rounded,
            'Customer Reviews & Ratings',
            selectedWorkshop == null
                ? null
                : () {
                    final wid = int.tryParse(
                      selectedWorkshop!['id']?.toString() ?? '',
                    );
                    if (wid == null) return;
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => WorkshopReviewsScreen(
                          workshopId: wid,
                          workshopName:
                              selectedWorkshop!['name']?.toString() ??
                              'Workshop',
                          isPublic: false,
                        ),
                      ),
                    );
                  },
          ),
          _profileOption(
            Icons.sos_rounded,
            'Roadside Assistance',
            _openRoadsideAssistance,
          ),
          _profileOption(
            Icons.add_business_outlined,
            'Add Another Branch',
            _createBranch,
          ),
          _profileOption(
            Icons.refresh,
            'Refresh Workshop Data',
            _loadWorkshopData,
          ),
          _profileOption(Icons.help_outline, 'Help & Support', _showHelp),
          _profileOption(Icons.logout, 'Log Out', _confirmLogout),
        ],
      ),
    );
  }

  Widget _profileOption(IconData icon, String title, VoidCallback? onTap) {
    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 10),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: Color(0xFFE5EAF0)),
      ),
      child: ListTile(
        leading: Icon(icon, color: workshopBlue),
        title: Text(title),
        trailing: const Icon(Icons.chevron_right),
        onTap: onTap,
      ),
    );
  }

  void _showHelp() {
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Workshop Help'),
        content: const Text(
          'Create your workshop, add one or more branches, manage services, review customer bookings, and create and track repair jobs for confirmed appointments.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  // ------------------------------------------------------------
  // REUSABLE WIDGETS
  // ------------------------------------------------------------

  Widget _pageLayout({required Widget child}) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 1050),
          child: child,
        ),
      ),
    );
  }

  Widget _card({required Widget child, EdgeInsetsGeometry? margin}) {
    return Container(
      width: double.infinity,
      margin: margin,
      padding: const EdgeInsets.all(17),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE5EAF0)),
      ),
      child: child,
    );
  }

  Widget _emptyCard(IconData icon, String title, String subtitle) {
    return _card(
      child: Column(
        children: [
          Icon(icon, size: 42, color: workshopBlue),
          const SizedBox(height: 12),
          Text(
            title,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontWeight: FontWeight.bold,
              color: workshopNavy,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            subtitle,
            textAlign: TextAlign.center,
            style: const TextStyle(color: Colors.blueGrey, fontSize: 12),
          ),
        ],
      ),
    );
  }

  Widget _statusBadge(String status) {
    final active = status == 'Active';

    final color = active ? Colors.green : Colors.grey;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.10),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        status,
        style: TextStyle(
          color: color,
          fontSize: 11,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }

  static const TextStyle _headingStyle = TextStyle(
    fontSize: 19,
    fontWeight: FontWeight.bold,
    color: workshopNavy,
  );

  static final ButtonStyle _primaryButtonStyle = ElevatedButton.styleFrom(
    backgroundColor: workshopBlue,
    foregroundColor: Colors.white,
  );
}
