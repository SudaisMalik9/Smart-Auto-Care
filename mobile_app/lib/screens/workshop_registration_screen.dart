import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../services/workshop_service.dart';

const Color _regBlue = Color(0xFF1565C0);
const Color _regNavy = Color(0xFF102A43);
const Color _regBg = Color(0xFFF5F7FB);

class WorkshopRegistrationScreen extends StatefulWidget {
  const WorkshopRegistrationScreen({super.key, this.initialApplications});

  final List<Map<String, dynamic>>? initialApplications;

  static const int maxDocumentBytes = 5 * 1024 * 1024;
  static const List<String> allowedExtensions = ['pdf', 'jpg', 'jpeg', 'png'];

  static String? validateDocument(String fileName, int byteLength) {
    final ext = fileName.contains('.')
        ? fileName.split('.').last.toLowerCase()
        : '';
    if (!allowedExtensions.contains(ext)) {
      return 'Only PDF, JPG, JPEG, or PNG files are allowed.';
    }
    if (byteLength <= 0) {
      return 'Selected document is empty.';
    }
    if (byteLength > maxDocumentBytes) {
      return 'Document must be 5 MB or smaller.';
    }
    return null;
  }

  @override
  State<WorkshopRegistrationScreen> createState() =>
      _WorkshopRegistrationScreenState();
}

class _WorkshopRegistrationScreenState
    extends State<WorkshopRegistrationScreen> {
  List<Map<String, dynamic>> _applications = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialApplications != null) {
      _applications = widget.initialApplications!
          .map((e) => Map<String, dynamic>.from(e))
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
      final list = await WorkshopService.getWorkshopOwnerApplications();
      if (!mounted) return;
      setState(() {
        _applications = list;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load workshop applications: $error';
      });
    }
  }

  bool get _hasActivePendingOrApproved {
    return _applications.any((app) {
      final s = (app['status']?.toString() ?? '').toUpperCase();
      return s == 'PENDING' || s == 'APPROVED';
    });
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

  Future<void> _openApplicationDialog() async {
    final submitted = await showDialog<bool>(
      context: context,
      builder: (_) => const _WorkshopApplicationDialog(),
    );

    if (submitted == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Workshop registration application submitted for admin review.',
          ),
        ),
      );
      if (widget.initialApplications == null) {
        await _loadApplications();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _regBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _regNavy,
        elevation: 0,
        title: const Text(
          'Register Your Workshop',
          style: TextStyle(color: _regNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: _regBlue),
            onPressed: _loadApplications,
          ),
        ],
      ),
      floatingActionButton: _hasActivePendingOrApproved
          ? null
          : FloatingActionButton.extended(
              onPressed: _openApplicationDialog,
              backgroundColor: _regBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.storefront_rounded),
              label: Text(
                _applications.isEmpty ? 'Apply Now' : 'Resubmit Application',
              ),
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
                        const SizedBox(height: 48),
                        const Icon(
                          Icons.store_mall_directory_outlined,
                          size: 64,
                          color: _regBlue,
                        ),
                        const SizedBox(height: 14),
                        const Text(
                          'Become a Workshop Partner',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.bold,
                            color: _regNavy,
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Submit your workshop details and business verification document (PDF, JPG, or PNG up to 5 MB) to get listed on Smart Auto Care.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.blueGrey, height: 1.5),
                        ),
                        const SizedBox(height: 20),
                        Center(
                          child: ElevatedButton.icon(
                            onPressed: _openApplicationDialog,
                            style: ElevatedButton.styleFrom(
                              backgroundColor: _regBlue,
                              foregroundColor: Colors.white,
                            ),
                            icon: const Icon(Icons.upload_file_rounded),
                            label: const Text('Submit Workshop Application'),
                          ),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(16),
                      itemCount: _applications.length,
                      itemBuilder: (context, index) {
                        final app = _applications[index];
                        final name =
                            app['business_name']?.toString() ?? 'Workshop';
                        final city = app['city']?.toString() ?? '';
                        final address =
                            app['business_address']?.toString() ?? '';
                        final status = (app['status']?.toString() ?? 'PENDING')
                            .toUpperCase();
                        final adminNote =
                            app['admin_note']?.toString().trim() ?? '';
                        final color = _statusColor(status);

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
                                        name,
                                        style: const TextStyle(
                                          fontSize: 16,
                                          fontWeight: FontWeight.bold,
                                          color: _regNavy,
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
                                        borderRadius: BorderRadius.circular(20),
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
                                if (address.isNotEmpty || city.isNotEmpty) ...[
                                  const SizedBox(height: 6),
                                  Text(
                                    [
                                      address,
                                      city,
                                    ].where((s) => s.isNotEmpty).join(', '),
                                    style: const TextStyle(
                                      color: Colors.blueGrey,
                                      fontSize: 13,
                                    ),
                                  ),
                                ],
                                if (adminNote.isNotEmpty) ...[
                                  const SizedBox(height: 10),
                                  Container(
                                    width: double.infinity,
                                    padding: const EdgeInsets.all(10),
                                    decoration: BoxDecoration(
                                      color: color.withValues(alpha: 0.08),
                                      borderRadius: BorderRadius.circular(10),
                                    ),
                                    child: Text(
                                      'Admin Note: $adminNote',
                                      style: TextStyle(
                                        color: color,
                                        fontSize: 12,
                                        fontWeight: FontWeight.w500,
                                      ),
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

class _WorkshopApplicationDialog extends StatefulWidget {
  const _WorkshopApplicationDialog();

  @override
  State<_WorkshopApplicationDialog> createState() =>
      _WorkshopApplicationDialogState();
}

class _WorkshopApplicationDialogState
    extends State<_WorkshopApplicationDialog> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _phoneController = TextEditingController();
  final _addressController = TextEditingController();
  final _cityController = TextEditingController();
  final _descriptionController = TextEditingController();

  List<int>? _docBytes;
  String? _docName;
  String? _docError;
  bool _isSubmitting = false;

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _phoneController.dispose();
    _addressController.dispose();
    _cityController.dispose();
    _descriptionController.dispose();
    super.dispose();
  }

  Future<void> _pickDocument() async {
    final picked = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: WorkshopRegistrationScreen.allowedExtensions,
    );
    if (picked.isEmpty) return;

    final file = picked.first;
    final bytes = await file.xFile.readAsBytes();
    final validationError = WorkshopRegistrationScreen.validateDocument(
      file.name,
      bytes.length,
    );

    if (!mounted) return;
    setState(() {
      if (validationError != null) {
        _docBytes = null;
        _docName = null;
        _docError = validationError;
      } else {
        _docBytes = bytes;
        _docName = file.name;
        _docError = null;
      }
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_docBytes == null || _docName == null) {
      setState(() {
        _docError =
            'Please attach a business document (PDF/JPG/PNG, max 5 MB).';
      });
      return;
    }

    setState(() => _isSubmitting = true);
    try {
      await WorkshopService.submitWorkshopOwnerApplication(
        fields: {
          'business_name': _nameController.text.trim(),
          'business_email': _emailController.text.trim(),
          'business_phone': _phoneController.text.trim(),
          'business_address': _addressController.text.trim(),
          'city': _cityController.text.trim(),
          'description': _descriptionController.text.trim(),
        },
        documentBytes: _docBytes!,
        documentFileName: _docName!,
      );
      if (!mounted) return;
      Navigator.pop(context, true);
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _docError = 'Submission failed: $error';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Workshop Registration'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              TextFormField(
                controller: _nameController,
                decoration: const InputDecoration(labelText: 'Business Name *'),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _emailController,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(
                  labelText: 'Business Email *',
                ),
                validator: (v) => v == null || !v.contains('@')
                    ? 'Enter a valid email'
                    : null,
              ),
              TextFormField(
                controller: _phoneController,
                keyboardType: TextInputType.phone,
                decoration: const InputDecoration(
                  labelText: 'Business Phone *',
                ),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _addressController,
                decoration: const InputDecoration(
                  labelText: 'Business Address *',
                ),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _cityController,
                decoration: const InputDecoration(labelText: 'City *'),
                validator: (v) =>
                    v == null || v.trim().isEmpty ? 'Required' : null,
              ),
              TextFormField(
                controller: _descriptionController,
                maxLines: 2,
                decoration: const InputDecoration(
                  labelText: 'Description (optional)',
                ),
              ),
              const SizedBox(height: 14),
              OutlinedButton.icon(
                onPressed: _isSubmitting ? null : _pickDocument,
                icon: const Icon(Icons.attach_file_rounded),
                label: Text(
                  _docName != null
                      ? 'Selected: $_docName'
                      : 'Attach Business Document (PDF/JPG/PNG) *',
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              if (_docError != null) ...[
                const SizedBox(height: 6),
                Text(
                  _docError!,
                  style: const TextStyle(color: Colors.red, fontSize: 12),
                ),
              ],
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          style: ElevatedButton.styleFrom(
            backgroundColor: _regBlue,
            foregroundColor: Colors.white,
          ),
          child: _isSubmitting
              ? const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: Colors.white,
                  ),
                )
              : const Text('Submit'),
        ),
      ],
    );
  }
}
