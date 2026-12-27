import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../services/workshop_service.dart';

const Color _appBlue = Color(0xFF1565C0);
const Color _appNavy = Color(0xFF102A43);
const Color _appBg = Color(0xFFF5F7FB);

class BranchApplicationsScreen extends StatefulWidget {
  const BranchApplicationsScreen({
    super.key,
    required this.workshopId,
    required this.workshopName,
    this.initialApplications,
  });

  final int workshopId;
  final String workshopName;
  final List<Map<String, dynamic>>? initialApplications;

  @override
  State<BranchApplicationsScreen> createState() =>
      _BranchApplicationsScreenState();
}

class _BranchApplicationsScreenState extends State<BranchApplicationsScreen> {
  List<Map<String, dynamic>> _applications = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialApplications != null) {
      _applications = widget.initialApplications!
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      _isLoading = false;
    } else {
      _loadApplications();
    }
  }

  Future<void> _loadApplications() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final list = await WorkshopService.getBranchApplications(
        workshopId: widget.workshopId,
      );
      if (!mounted) return;
      setState(() {
        _applications = list;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load branch applications: $error';
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Color _statusColor(String status) {
    switch (status.toUpperCase()) {
      case 'APPROVED':
        return Colors.green;
      case 'REJECTED':
        return Colors.red;
      default:
        return Colors.orange;
    }
  }

  Future<void> _openApplyDialog() async {
    final formKey = GlobalKey<FormState>();
    final nameController = TextEditingController();
    final cityController = TextEditingController();
    final addressController = TextEditingController();
    final phoneController = TextEditingController();
    final emailController = TextEditingController();
    final descController = TextEditingController();
    final mgrFirstController = TextEditingController();
    final mgrLastController = TextEditingController();
    final mgrUserController = TextEditingController();
    final mgrEmailController = TextEditingController();
    final mgrPassController = TextEditingController();
    final mgrConfirmController = TextEditingController();

    String managerMode = 'NONE';
    List<int>? docBytes;
    String? docName;

    final submitted = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSubmitting = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('New Branch Application'),
              content: Form(
                key: formKey,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      TextFormField(
                        controller: nameController,
                        decoration: const InputDecoration(
                          labelText: 'Branch Name *',
                        ),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      TextFormField(
                        controller: cityController,
                        decoration: const InputDecoration(labelText: 'City *'),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      TextFormField(
                        controller: addressController,
                        decoration: const InputDecoration(
                          labelText: 'Address *',
                        ),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      TextFormField(
                        controller: phoneController,
                        decoration: const InputDecoration(labelText: 'Phone'),
                      ),
                      TextFormField(
                        controller: emailController,
                        decoration: const InputDecoration(labelText: 'Email'),
                      ),
                      TextFormField(
                        controller: descController,
                        decoration: const InputDecoration(
                          labelText: 'Description',
                        ),
                      ),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<String>(
                        initialValue: managerMode,
                        decoration: const InputDecoration(
                          labelText: 'Branch Manager Assignment',
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'NONE',
                            child: Text('Assign Later'),
                          ),
                          DropdownMenuItem(
                            value: 'NEW',
                            child: Text('Create New Branch Manager'),
                          ),
                        ],
                        onChanged: (v) {
                          if (v != null) {
                            setDialogState(() => managerMode = v);
                          }
                        },
                      ),
                      if (managerMode == 'NEW') ...[
                        TextFormField(
                          controller: mgrFirstController,
                          decoration: const InputDecoration(
                            labelText: 'Manager First Name *',
                          ),
                          validator: (v) =>
                              v == null || v.trim().isEmpty ? 'Required' : null,
                        ),
                        TextFormField(
                          controller: mgrLastController,
                          decoration: const InputDecoration(
                            labelText: 'Manager Last Name *',
                          ),
                          validator: (v) =>
                              v == null || v.trim().isEmpty ? 'Required' : null,
                        ),
                        TextFormField(
                          controller: mgrUserController,
                          decoration: const InputDecoration(
                            labelText: 'Manager Username *',
                          ),
                          validator: (v) =>
                              v == null || v.trim().isEmpty ? 'Required' : null,
                        ),
                        TextFormField(
                          controller: mgrEmailController,
                          decoration: const InputDecoration(
                            labelText: 'Manager Email *',
                          ),
                          validator: (v) =>
                              v == null || v.trim().isEmpty ? 'Required' : null,
                        ),
                        TextFormField(
                          controller: mgrPassController,
                          obscureText: true,
                          decoration: const InputDecoration(
                            labelText: 'Manager Password *',
                          ),
                          validator: (v) => v == null || v.length < 8
                              ? 'Min 8 characters'
                              : null,
                        ),
                        TextFormField(
                          controller: mgrConfirmController,
                          obscureText: true,
                          decoration: const InputDecoration(
                            labelText: 'Confirm Manager Password *',
                          ),
                          validator: (v) => v != mgrPassController.text
                              ? 'Passwords do not match'
                              : null,
                        ),
                      ],
                      const SizedBox(height: 14),
                      OutlinedButton.icon(
                        onPressed: isSubmitting
                            ? null
                            : () async {
                                final picked = await FilePicker.pickFiles(
                                  type: FileType.custom,
                                  allowedExtensions: const [
                                    'pdf',
                                    'jpg',
                                    'jpeg',
                                    'png',
                                  ],
                                  withData: true,
                                );
                                if (picked != null && picked.files.isNotEmpty) {
                                  final file = picked.files.first;
                                  setDialogState(() {
                                    docBytes = file.bytes;
                                    docName = file.name;
                                  });
                                }
                              },
                        icon: const Icon(Icons.upload_file_rounded),
                        label: Text(
                          docName == null
                              ? 'Attach Verification PDF / Image'
                              : 'Attached: $docName',
                          overflow: TextOverflow.ellipsis,
                        ),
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
                          if (!formKey.currentState!.validate()) return;
                          setDialogState(() => isSubmitting = true);
                          try {
                            final fields = <String, String>{
                              'name': nameController.text.trim(),
                              'city': cityController.text.trim(),
                              'address': addressController.text.trim(),
                              'phone': phoneController.text.trim(),
                              'email': emailController.text.trim(),
                              'description': descController.text.trim(),
                              'manager_mode': managerMode,
                              if (managerMode == 'NEW') ...{
                                'manager_first_name': mgrFirstController.text
                                    .trim(),
                                'manager_last_name': mgrLastController.text
                                    .trim(),
                                'manager_username': mgrUserController.text
                                    .trim(),
                                'manager_email': mgrEmailController.text.trim(),
                                'manager_password': mgrPassController.text,
                                'manager_password_confirm':
                                    mgrConfirmController.text,
                              },
                            };
                            await WorkshopService.submitBranchApplication(
                              workshopId: widget.workshopId,
                              fields: fields,
                              documentBytes: docBytes,
                              documentFileName: docName,
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSubmitting = false);
                            if (mounted) {
                              _showMessage('Submission failed: $error');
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

    nameController.dispose();
    cityController.dispose();
    addressController.dispose();
    phoneController.dispose();
    emailController.dispose();
    descController.dispose();
    mgrFirstController.dispose();
    mgrLastController.dispose();
    mgrUserController.dispose();
    mgrEmailController.dispose();
    mgrPassController.dispose();
    mgrConfirmController.dispose();

    if (submitted == true && mounted) {
      _showMessage('Branch registration application submitted.');
      await _loadApplications();
    }
  }

  Widget _buildCard(Map<String, dynamic> app) {
    final name = app['name']?.toString() ?? 'Branch';
    final city = app['city']?.toString() ?? '';
    final address = app['address']?.toString() ?? '';
    final status = (app['status']?.toString() ?? 'PENDING').toUpperCase();
    final adminNote = app['admin_note']?.toString() ?? '';
    final color = _statusColor(status);

    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 12),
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
                    name,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: _appNavy,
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
            const SizedBox(height: 6),
            Text(
              [address, city].where((s) => s.isNotEmpty).join(', '),
              style: const TextStyle(color: Colors.blueGrey),
            ),
            if (adminNote.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(
                'Admin note: $adminNote',
                style: const TextStyle(color: _appNavy, fontSize: 13),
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
      backgroundColor: _appBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _appNavy,
        elevation: 0,
        title: const Text(
          'Branch Applications',
          style: TextStyle(color: _appNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadApplications,
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openApplyDialog,
        backgroundColor: _appBlue,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.add_business_rounded),
        label: const Text('Apply New Branch'),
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
                      onPressed: _loadApplications,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : RefreshIndicator(
              onRefresh: _loadApplications,
              child: _applications.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: [
                        const SizedBox(height: 80),
                        const Icon(
                          Icons.store_mall_directory_outlined,
                          size: 64,
                          color: Colors.blueGrey,
                        ),
                        const SizedBox(height: 12),
                        Text(
                          'No branch applications for ${widget.workshopName}.',
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _appNavy,
                          ),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.fromLTRB(16, 16, 16, 84),
                      itemCount: _applications.length,
                      itemBuilder: (context, index) =>
                          _buildCard(_applications[index]),
                    ),
            ),
    );
  }
}
