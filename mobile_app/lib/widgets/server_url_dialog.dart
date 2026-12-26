import 'package:material_ui/material_ui.dart';

import '../services/api_config.dart';

const Color _dialogBlue = Color(0xFF1565C0);
const Color _dialogNavy = Color(0xFF102A43);

Future<void> showServerUrlDialog(BuildContext context) async {
  final controller = TextEditingController(text: ApiConfig.baseUrl);
  String? validationError;
  String? testMessage;
  bool? testOk;
  bool isTesting = false;
  bool isSaving = false;

  await showDialog<void>(
    context: context,
    builder: (dialogContext) {
      return StatefulBuilder(
        builder: (innerContext, setDialogState) {
          Future<void> runTest() async {
            setDialogState(() {
              validationError = null;
              testMessage = null;
              testOk = null;
              isTesting = true;
            });

            final result = await ApiConfig.testConnection(
              candidateUrl: controller.text,
            );

            if (!dialogContext.mounted) return;
            setDialogState(() {
              isTesting = false;
              testOk = result.ok;
              testMessage = result.message;
            });
          }

          Future<void> saveUrl() async {
            setDialogState(() {
              validationError = null;
              isSaving = true;
            });

            try {
              final normalized = await ApiConfig.setBaseUrl(controller.text);
              if (!dialogContext.mounted) return;
              Navigator.pop(dialogContext);
              if (context.mounted) {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text('Server URL saved: $normalized'),
                    backgroundColor: Colors.green,
                  ),
                );
              }
            } on FormatException catch (e) {
              setDialogState(() {
                isSaving = false;
                validationError = e.message;
              });
            } catch (e) {
              setDialogState(() {
                isSaving = false;
                validationError = 'Unable to save URL: $e';
              });
            }
          }

          Future<void> resetUrl() async {
            await ApiConfig.resetBaseUrl();
            if (!dialogContext.mounted) return;
            controller.text = ApiConfig.defaultBaseUrl;
            setDialogState(() {
              validationError = null;
              testOk = null;
              testMessage = null;
            });
            if (context.mounted) {
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(
                    'Server URL reset to default: ${ApiConfig.defaultBaseUrl}',
                  ),
                ),
              );
            }
          }

          return AlertDialog(
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(18),
            ),
            title: const Row(
              children: [
                Icon(Icons.settings_rounded, color: _dialogBlue),
                SizedBox(width: 10),
                Text(
                  'Server URL',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: _dialogNavy,
                  ),
                ),
              ],
            ),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Paste the live backend or Cloudflare tunnel URL:',
                    style: TextStyle(color: Colors.blueGrey, fontSize: 13),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: controller,
                    keyboardType: TextInputType.url,
                    autocorrect: false,
                    decoration: InputDecoration(
                      labelText: 'Backend API URL',
                      hintText: 'https://your-tunnel.trycloudflare.com/api/',
                      errorText: validationError,
                      border: const OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      OutlinedButton.icon(
                        onPressed: isTesting || isSaving ? null : runTest,
                        icon: isTesting
                            ? const SizedBox(
                                width: 15,
                                height: 15,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                ),
                              )
                            : const Icon(Icons.wifi_tethering_rounded),
                        label: const Text('Test Connection'),
                      ),
                      const SizedBox(width: 8),
                      TextButton(
                        onPressed: isTesting || isSaving ? null : resetUrl,
                        child: const Text('Reset Default'),
                      ),
                    ],
                  ),
                  if (testMessage != null) ...[
                    const SizedBox(height: 10),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: testOk == true
                            ? const Color(0xFFE8F5E9)
                            : const Color(0xFFFFEBEE),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        testMessage!,
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: testOk == true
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
                onPressed: isSaving ? null : () => Navigator.pop(dialogContext),
                child: const Text('Cancel'),
              ),
              ElevatedButton(
                onPressed: isSaving ? null : saveUrl,
                style: ElevatedButton.styleFrom(
                  backgroundColor: _dialogBlue,
                  foregroundColor: Colors.white,
                ),
                child: Text(isSaving ? 'Saving...' : 'Save'),
              ),
            ],
          );
        },
      );
    },
  );

  controller.dispose();
}
