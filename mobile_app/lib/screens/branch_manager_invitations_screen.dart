import 'package:material_ui/material_ui.dart';

import '../services/workshop_service.dart';

const Color _bmInvBlue = Color(0xFF1565C0);
const Color _bmInvNavy = Color(0xFF102A43);
const Color _bmInvBg = Color(0xFFF5F7FB);

class BranchManagerInvitationsScreen extends StatefulWidget {
  const BranchManagerInvitationsScreen({
    super.key,
    required this.branchId,
    required this.branchName,
    this.initialInvitations,
  });

  final int branchId;
  final String branchName;
  final List<Map<String, dynamic>>? initialInvitations;

  @override
  State<BranchManagerInvitationsScreen> createState() =>
      _BranchManagerInvitationsScreenState();
}

class _BranchManagerInvitationsScreenState
    extends State<BranchManagerInvitationsScreen> {
  List<Map<String, dynamic>> _invitations = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialInvitations != null) {
      _invitations = widget.initialInvitations!
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      _isLoading = false;
    } else {
      _loadInvitations();
    }
  }

  Future<void> _loadInvitations() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final list = await WorkshopService.getBranchManagerInvitations(
        widget.branchId,
      );
      if (!mounted) return;
      setState(() {
        _invitations = list;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load manager invitations: $error';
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
      case 'REVOKED':
      case 'EXPIRED':
        return Colors.red;
      default:
        return Colors.orange;
    }
  }

  Future<void> _openInviteDialog() async {
    final emailController = TextEditingController();
    final formKey = GlobalKey<FormState>();

    final sent = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        bool isSending = false;
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Invite Branch Manager'),
              content: Form(
                key: formKey,
                child: TextFormField(
                  controller: emailController,
                  keyboardType: TextInputType.emailAddress,
                  decoration: InputDecoration(
                    labelText: 'Manager Email',
                    hintText: 'manager@example.com',
                    helperText: 'For ${widget.branchName}',
                  ),
                  validator: (v) {
                    final value = v?.trim() ?? '';
                    if (value.isEmpty || !value.contains('@')) {
                      return 'Enter a valid email address';
                    }
                    return null;
                  },
                ),
              ),
              actions: [
                TextButton(
                  onPressed: isSending
                      ? null
                      : () => Navigator.pop(dialogContext, false),
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: isSending
                      ? null
                      : () async {
                          if (!formKey.currentState!.validate()) return;
                          if (widget.initialInvitations != null) {
                            _invitations.insert(0, {
                              'id': DateTime.now().millisecondsSinceEpoch,
                              'email': emailController.text.trim(),
                              'status': 'PENDING',
                            });
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                            return;
                          }
                          setDialogState(() => isSending = true);
                          try {
                            await WorkshopService.createBranchManagerInvitation(
                              widget.branchId,
                              email: emailController.text.trim(),
                            );
                            if (dialogContext.mounted) {
                              Navigator.pop(dialogContext, true);
                            }
                          } catch (error) {
                            setDialogState(() => isSending = false);
                            if (mounted) {
                              _showMessage('Failed to send invite: $error');
                            }
                          }
                        },
                  child: Text(isSending ? 'Sending...' : 'Send Invite'),
                ),
              ],
            );
          },
        );
      },
    );

    emailController.dispose();

    if (sent == true && mounted) {
      if (widget.initialInvitations != null) {
        setState(() {});
      } else {
        await _loadInvitations();
      }
      if (mounted) _showMessage('Branch Manager invitation sent.');
    }
  }

  Future<void> _revoke(Map<String, dynamic> invitation) async {
    final id = int.tryParse(invitation['id']?.toString() ?? '');
    if (id == null) return;

    if (widget.initialInvitations != null) {
      setState(() => invitation['status'] = 'REVOKED');
      _showMessage('Invitation revoked.');
      return;
    }

    try {
      await WorkshopService.revokeBranchManagerInvitation(id);
      if (!mounted) return;
      _showMessage('Invitation revoked.');
      await _loadInvitations();
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to revoke invitation: $error');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _bmInvBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _bmInvNavy,
        elevation: 0,
        title: const Text(
          'Branch Manager Invites',
          style: TextStyle(color: _bmInvNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadInvitations,
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openInviteDialog,
        backgroundColor: _bmInvBlue,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.person_add_alt_1_rounded),
        label: const Text('Invite Manager'),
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
                      onPressed: _loadInvitations,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : RefreshIndicator(
              onRefresh: _loadInvitations,
              child: _invitations.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: [
                        const SizedBox(height: 80),
                        const Icon(
                          Icons.mail_outline_rounded,
                          size: 64,
                          color: Colors.blueGrey,
                        ),
                        const SizedBox(height: 12),
                        Text(
                          'No manager invitations for ${widget.branchName}.',
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _bmInvNavy,
                          ),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.fromLTRB(16, 16, 16, 84),
                      itemCount: _invitations.length,
                      itemBuilder: (context, index) {
                        final inv = _invitations[index];
                        final email = inv['email']?.toString() ?? 'Unknown';
                        final status = (inv['status']?.toString() ?? 'PENDING')
                            .toUpperCase();
                        final color = _statusColor(status);
                        final canRevoke =
                            status == 'PENDING' ||
                            status == 'PENDING_ADMIN_APPROVAL';

                        return Card(
                          color: Colors.white,
                          elevation: 0,
                          margin: const EdgeInsets.only(bottom: 12),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                            side: const BorderSide(color: Color(0xFFE3EAF3)),
                          ),
                          child: ListTile(
                            title: Text(
                              email,
                              style: const TextStyle(
                                fontWeight: FontWeight.bold,
                                color: _bmInvNavy,
                              ),
                            ),
                            subtitle: Text(
                              status.replaceAll('_', ' '),
                              style: TextStyle(
                                color: color,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            trailing: canRevoke
                                ? TextButton(
                                    onPressed: () => _revoke(inv),
                                    style: TextButton.styleFrom(
                                      foregroundColor: Colors.red,
                                    ),
                                    child: const Text('Revoke'),
                                  )
                                : null,
                          ),
                        );
                      },
                    ),
            ),
    );
  }
}
