import 'package:material_ui/material_ui.dart';

import '../services/api_config.dart';

const Color _dialogBlue = Color(0xFF1565C0);
const Color _dialogNavy = Color(0xFF102A43);

Future<void> showServerUrlDialog(BuildContext context) {
  return showDialog<void>(
    context: context,
    builder: (dialogContext) => const _ServerUrlDialog(),
  );
}

class _ServerUrlDialog extends StatefulWidget {
  const _ServerUrlDialog();

  @override
  State<_ServerUrlDialog> createState() => _ServerUrlDialogState();
}

class _ServerUrlDialogState extends State<_ServerUrlDialog> {
  late final TextEditingController _controller;

  String? _validationError;
  String? _testMessage;
  bool? _testOk;
  bool _isTesting = false;
  bool _isSaving = false;
  bool _isSyncing = false;

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController(text: ApiConfig.baseUrl);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _runTest() async {
    setState(() {
      _validationError = null;
      _testMessage = null;
      _testOk = null;
      _isTesting = true;
    });

    final result = await ApiConfig.testConnection(
      candidateUrl: _controller.text,
    );

    if (!mounted) return;
    setState(() {
      _isTesting = false;
      _testOk = result.ok;
      _testMessage = result.message;
    });
  }

  Future<void> _saveUrl() async {
    setState(() {
      _validationError = null;
      _isSaving = true;
    });

    try {
      final normalized = await ApiConfig.setBaseUrl(_controller.text);
      if (!mounted) return;
      final messenger = ScaffoldMessenger.maybeOf(context);
      Navigator.pop(context);
      messenger?.showSnackBar(
        SnackBar(
          content: Text('Server URL saved: $normalized'),
          backgroundColor: Colors.green,
        ),
      );
    } on FormatException catch (e) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _validationError = e.message;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isSaving = false;
        _validationError = 'Unable to save URL: $e';
      });
    }
  }

  Future<void> _autoSyncUrl() async {
    setState(() {
      _validationError = null;
      _testMessage = null;
      _testOk = null;
      _isSyncing = true;
    });

    final discovered = await ApiConfig.refreshDiscoveredBaseUrl(force: true);
    if (!mounted) return;
    if (discovered != null) {
      _controller.text = discovered;
      setState(() {
        _isSyncing = false;
        _testOk = true;
        _testMessage = 'Auto-synced live server: $discovered';
      });
    } else {
      setState(() {
        _isSyncing = false;
        _testOk = false;
        _testMessage = 'No live demo server found yet. Run Start_Smart_Auto_Care_Public.bat on the host laptop first.';
      });
    }
  }

  Future<void> _resetUrl() async {
    await ApiConfig.resetBaseUrl();
    if (!mounted) return;
    _controller.text = ApiConfig.defaultBaseUrl;
    setState(() {
      _validationError = null;
      _testOk = null;
      _testMessage = null;
    });
    ScaffoldMessenger.maybeOf(context)?.showSnackBar(
      SnackBar(
        content: Text(
          'Server URL reset to default: ${ApiConfig.defaultBaseUrl}',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
      title: const Row(
        children: [
          Icon(Icons.settings_rounded, color: _dialogBlue),
          SizedBox(width: 10),
          Text(
            'Server URL',
            style: TextStyle(fontWeight: FontWeight.bold, color: _dialogNavy),
          ),
        ],
      ),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Auto-syncs automatically when Start_Smart_Auto_Care_Public.bat is running, or enter a custom URL:',
              style: TextStyle(color: Colors.blueGrey, fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _controller,
              keyboardType: TextInputType.url,
              autocorrect: false,
              decoration: InputDecoration(
                labelText: 'Backend API URL',
                hintText: 'https://your-tunnel.trycloudflare.com/api/',
                errorText: _validationError,
                border: const OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                OutlinedButton.icon(
                  onPressed: _isTesting || _isSaving || _isSyncing
                      ? null
                      : _autoSyncUrl,
                  icon: _isSyncing
                      ? const SizedBox(
                          width: 15,
                          height: 15,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.sync_rounded),
                  label: const Text('Auto-Sync Live'),
                ),
                OutlinedButton.icon(
                  onPressed: _isTesting || _isSaving || _isSyncing
                      ? null
                      : _runTest,
                  icon: _isTesting
                      ? const SizedBox(
                          width: 15,
                          height: 15,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.wifi_tethering_rounded),
                  label: const Text('Test Connection'),
                ),
                TextButton(
                  onPressed: _isTesting || _isSaving || _isSyncing
                      ? null
                      : _resetUrl,
                  child: const Text('Reset Default'),
                ),
              ],
            ),
            if (_testMessage != null) ...[
              const SizedBox(height: 10),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: _testOk == true
                      ? const Color(0xFFE8F5E9)
                      : const Color(0xFFFFEBEE),
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  _testMessage!,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: _testOk == true
                        ? Colors.green.shade800
                        : Colors.red.shade800,
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSaving ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSaving ? null : _saveUrl,
          style: ElevatedButton.styleFrom(
            backgroundColor: _dialogBlue,
            foregroundColor: Colors.white,
          ),
          child: Text(_isSaving ? 'Saving...' : 'Save'),
        ),
      ],
    );
  }
}
