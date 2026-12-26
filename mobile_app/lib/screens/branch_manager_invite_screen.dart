import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../services/branch_manager_service.dart';

const Color _invBlue = Color(0xFF1565C0);
const Color _invNavy = Color(0xFF102A43);
const Color _invBg = Color(0xFFF5F7FB);

class BranchManagerInviteScreen extends StatefulWidget {
  const BranchManagerInviteScreen({
    super.key,
    this.initialToken,
    this.initialInvitation,
  });

  final String? initialToken;
  final Map<String, dynamic>? initialInvitation;

  @override
  State<BranchManagerInviteScreen> createState() =>
      _BranchManagerInviteScreenState();
}

class _BranchManagerInviteScreenState extends State<BranchManagerInviteScreen> {
  final _tokenController = TextEditingController();
  final _formKey = GlobalKey<FormState>();

  final _emailController = TextEditingController();
  final _usernameController = TextEditingController();
  final _firstNameController = TextEditingController();
  final _lastNameController = TextEditingController();
  final _phoneController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();

  Map<String, dynamic>? _invitation;
  bool _isVerifying = false;
  bool _isSubmitting = false;
  String? _statusMessage;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialToken != null && widget.initialToken!.isNotEmpty) {
      _tokenController.text = widget.initialToken!;
    }
    if (widget.initialInvitation != null) {
      _invitation = Map<String, dynamic>.from(widget.initialInvitation!);
      _emailController.text = _invitation?['email']?.toString() ?? '';
    } else if (widget.initialToken != null && widget.initialToken!.isNotEmpty) {
      _verifyToken();
    }
  }

  @override
  void dispose() {
    _tokenController.dispose();
    _emailController.dispose();
    _usernameController.dispose();
    _firstNameController.dispose();
    _lastNameController.dispose();
    _phoneController.dispose();
    _passwordController.dispose();
    _confirmPasswordController.dispose();
    super.dispose();
  }

  Future<void> _verifyToken() async {
    final token = BranchManagerService.extractInviteToken(
      _tokenController.text,
    );
    if (token == null) {
      setState(() => _error = 'Enter a valid invitation link or token.');
      return;
    }

    setState(() {
      _isVerifying = true;
      _error = null;
      _statusMessage = null;
    });

    try {
      final data = await BranchManagerService.verifyInvitation(token);
      if (!mounted) return;
      setState(() {
        _tokenController.text = token;
        _invitation = data;
        _emailController.text = data['email']?.toString() ?? '';
        _isVerifying = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isVerifying = false;
        _invitation = null;
        _error = 'Invalid or expired invitation: $error';
      });
    }
  }

  Future<void> _acceptAuthenticated() async {
    final token = BranchManagerService.extractInviteToken(
      _tokenController.text,
    );
    if (token == null || _isSubmitting) return;

    setState(() {
      _isSubmitting = true;
      _error = null;
    });

    try {
      await BranchManagerService.acceptInvitation(token);
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _statusMessage = 'Invitation accepted! Your Branch Manager request is now pending administrator approval.';
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _error = 'Unable to accept invitation: $error';
      });
    }
  }

  Future<void> _registerFromInvite() async {
    if (!_formKey.currentState!.validate() || _isSubmitting) return;
    final token = BranchManagerService.extractInviteToken(
      _tokenController.text,
    );
    if (token == null) return;

    setState(() {
      _isSubmitting = true;
      _error = null;
    });

    try {
      await BranchManagerService.registerWithInvitation(
        token: token,
        email: _emailController.text,
        username: _usernameController.text,
        firstName: _firstNameController.text,
        lastName: _lastNameController.text,
        phone: _phoneController.text,
        password: _passwordController.text,
        passwordConfirm: _confirmPasswordController.text,
      );
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _statusMessage = 'Registration submitted! Log in to view your Pending Admin Approval status.';
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _error = 'Unable to register with invitation: $error';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final isLoggedIn =
        ApiService.authToken != null && ApiService.authToken!.isNotEmpty;

    return Scaffold(
      backgroundColor: _invBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _invNavy,
        elevation: 0,
        title: const Text(
          'Branch Manager Invitation',
          style: TextStyle(color: _invNavy, fontWeight: FontWeight.bold),
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(18),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 560),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Card(
                  color: Colors.white,
                  elevation: 0,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(16),
                    side: const BorderSide(color: Color(0xFFE3EAF3)),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Invitation Link or Token',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: _invNavy,
                          ),
                        ),
                        const SizedBox(height: 8),
                        TextField(
                          controller: _tokenController,
                          decoration: const InputDecoration(
                            hintText: 'smartautocare://branch-manager-invite?token=...',
                            border: OutlineInputBorder(),
                          ),
                        ),
                        const SizedBox(height: 12),
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton(
                            onPressed: _isVerifying ? null : _verifyToken,
                            style: ElevatedButton.styleFrom(
                              backgroundColor: _invBlue,
                              foregroundColor: Colors.white,
                            ),
                            child: Text(
                              _isVerifying
                                  ? 'Verifying...'
                                  : 'Verify Invitation',
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: const TextStyle(color: Colors.red)),
                ],
                if (_statusMessage != null) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: const Color(0xFFE8F5E9),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Text(
                      _statusMessage!,
                      style: const TextStyle(
                        color: Colors.green,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
                if (_invitation != null) ...[
                  const SizedBox(height: 16),
                  Card(
                    color: Colors.white,
                    elevation: 0,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(16),
                      side: const BorderSide(color: Color(0xFFE3EAF3)),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _invitation!['workshop_name']?.toString() ??
                                'Workshop',
                            style: const TextStyle(
                              fontSize: 18,
                              fontWeight: FontWeight.bold,
                              color: _invNavy,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'Branch: ${_invitation!['branch_name'] ?? ''} '
                            '(${_invitation!['branch_city'] ?? ''})',
                            style: const TextStyle(color: Colors.blueGrey),
                          ),
                          if (isLoggedIn) ...[
                            const SizedBox(height: 16),
                            SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: _isSubmitting
                                    ? null
                                    : _acceptAuthenticated,
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: Colors.green,
                                  foregroundColor: Colors.white,
                                ),
                                child: Text(
                                  _isSubmitting
                                      ? 'Accepting...'
                                      : 'Accept Invitation',
                                ),
                              ),
                            ),
                          ] else ...[
                            const Divider(height: 24),
                            const Text(
                              'Register as Branch Manager',
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                color: _invNavy,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Form(
                              key: _formKey,
                              child: Column(
                                children: [
                                  TextFormField(
                                    controller: _emailController,
                                    decoration: const InputDecoration(
                                      labelText: 'Invited Email',
                                    ),
                                    validator: (v) =>
                                        v == null || v.trim().isEmpty
                                        ? 'Required'
                                        : null,
                                  ),
                                  TextFormField(
                                    controller: _usernameController,
                                    decoration: const InputDecoration(
                                      labelText: 'Username',
                                    ),
                                    validator: (v) =>
                                        v == null || v.trim().isEmpty
                                        ? 'Required'
                                        : null,
                                  ),
                                  TextFormField(
                                    controller: _firstNameController,
                                    decoration: const InputDecoration(
                                      labelText: 'First Name',
                                    ),
                                    validator: (v) =>
                                        v == null || v.trim().isEmpty
                                        ? 'Required'
                                        : null,
                                  ),
                                  TextFormField(
                                    controller: _lastNameController,
                                    decoration: const InputDecoration(
                                      labelText: 'Last Name',
                                    ),
                                    validator: (v) =>
                                        v == null || v.trim().isEmpty
                                        ? 'Required'
                                        : null,
                                  ),
                                  TextFormField(
                                    controller: _phoneController,
                                    decoration: const InputDecoration(
                                      labelText: 'Phone (optional)',
                                    ),
                                  ),
                                  TextFormField(
                                    controller: _passwordController,
                                    obscureText: true,
                                    decoration: const InputDecoration(
                                      labelText: 'Password',
                                    ),
                                    validator: (v) => v == null || v.length < 8
                                        ? 'Minimum 8 characters'
                                        : null,
                                  ),
                                  TextFormField(
                                    controller: _confirmPasswordController,
                                    obscureText: true,
                                    decoration: const InputDecoration(
                                      labelText: 'Confirm Password',
                                    ),
                                    validator: (v) =>
                                        v != _passwordController.text
                                        ? 'Passwords do not match'
                                        : null,
                                  ),
                                  const SizedBox(height: 16),
                                  SizedBox(
                                    width: double.infinity,
                                    child: ElevatedButton(
                                      onPressed: _isSubmitting
                                          ? null
                                          : _registerFromInvite,
                                      style: ElevatedButton.styleFrom(
                                        backgroundColor: _invBlue,
                                        foregroundColor: Colors.white,
                                      ),
                                      child: Text(
                                        _isSubmitting
                                            ? 'Submitting...'
                                            : 'Register & Accept Invite',
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
