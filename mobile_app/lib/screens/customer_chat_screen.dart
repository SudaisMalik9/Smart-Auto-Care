import 'package:material_ui/material_ui.dart';

import '../services/chat_service.dart';
import 'chat_conversation_screen.dart';

class CustomerChatScreen extends StatefulWidget {
  const CustomerChatScreen({super.key});

  @override
  State<CustomerChatScreen> createState() => _CustomerChatScreenState();
}

class _CustomerChatScreenState extends State<CustomerChatScreen> {
  List<Map<String, dynamic>> _conversations = [];

  bool _isLoading = true;
  bool _isStartingChat = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadConversations();
  }

  // Load existing conversations.
  Future<void> _loadConversations() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final conversations = await ChatService.getConversations();

      if (!mounted) return;

      setState(() {
        _conversations = conversations;
        _isLoading = false;
      });
    } catch (e) {
      if (!mounted) return;

      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  // Format conversation date.
  String _formatDate(String? value) {
    if (value == null) return '';

    final date = DateTime.tryParse(value);
    if (date == null) return '';

    final localDate = date.toLocal();

    return '${localDate.day}/${localDate.month}/${localDate.year}';
  }

  // Display messages.
  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  // Select a workshop branch.
  Future<int?> _selectWorkshopBranch(
    List<Map<String, dynamic>> branches,
  ) async {
    final validBranches = branches.where((branch) {
      return int.tryParse(branch['id']?.toString() ?? '') != null;
    }).toList();

    if (validBranches.isEmpty) {
      _showMessage('No valid workshop branches are available.');
      return null;
    }

    int? selectedBranchId = int.parse(validBranches.first['id'].toString());

    return showDialog<int>(
      context: context,
      builder: (dialogContext) {
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(18),
              ),
              title: const Text(
                'Start New Chat',
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  color: Color(0xFF102A43),
                ),
              ),
              content: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Select a workshop to start a conversation.',
                    style: TextStyle(color: Colors.blueGrey, fontSize: 13),
                  ),
                  const SizedBox(height: 18),
                  DropdownButtonFormField<int>(
                    initialValue: selectedBranchId,
                    isExpanded: true,
                    decoration: InputDecoration(
                      labelText: 'Workshop Branch',
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                    items: validBranches.map((branch) {
                      final id = int.parse(branch['id'].toString());

                      final workshopName =
                          branch['workshop_name']?.toString() ?? 'Workshop';

                      final branchName =
                          branch['name']?.toString() ?? 'Main Branch';

                      final city = branch['city']?.toString() ?? '';

                      return DropdownMenuItem<int>(
                        value: id,
                        child: Text(
                          '$workshopName - $branchName'
                          '${city.isNotEmpty ? ' ($city)' : ''}',
                          overflow: TextOverflow.ellipsis,
                        ),
                      );
                    }).toList(),
                    onChanged: (value) {
                      setDialogState(() {
                        selectedBranchId = value;
                      });
                    },
                  ),
                ],
              ),
              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.pop(dialogContext);
                  },
                  child: const Text('Cancel'),
                ),
                ElevatedButton(
                  onPressed: selectedBranchId == null
                      ? null
                      : () {
                          Navigator.pop(dialogContext, selectedBranchId);
                        },
                  child: const Text('Continue'),
                ),
              ],
            );
          },
        );
      },
    );
  }

  // Start a new conversation.
  Future<void> _startNewChat() async {
    if (_isStartingChat) return;

    setState(() {
      _isStartingChat = true;
    });

    try {
      // Retrieve available workshop branches.
      final branches = await ChatService.getAvailableBranches();

      if (!mounted) return;

      if (branches.isEmpty) {
        _showMessage('No active workshops are currently available.');
        return;
      }

      // Customer selects a workshop.
      final branchId = await _selectWorkshopBranch(branches);

      if (!mounted || branchId == null) return;

      // Reuse an existing open conversation for this branch.
      final existingConversations = _conversations.where((conversation) {
        final existingBranchId = int.tryParse(
          conversation['branch']?.toString() ?? '',
        );

        final status = conversation['status']?.toString().toUpperCase();

        return existingBranchId == branchId && status == 'OPEN';
      }).toList();

      if (existingConversations.isNotEmpty) {
        await _openConversation(existingConversations.first);
        return;
      }

      // Create a new conversation through the backend.
      final conversation = await ChatService.startConversation(
        branchId: branchId,
        subject: 'General enquiry',
      );

      if (!mounted) return;

      // Open the new conversation.
      await _openConversation(conversation);
    } catch (e) {
      if (!mounted) return;

      _showMessage('Unable to start chat: $e');
    } finally {
      if (mounted) {
        setState(() {
          _isStartingChat = false;
        });
      }
    }
  }

  // Open conversation screen.
  Future<void> _openConversation(Map<String, dynamic> conversation) async {
    final conversationId = int.tryParse(conversation['id']?.toString() ?? '');

    if (conversationId == null) {
      _showMessage('Invalid conversation ID.');
      return;
    }

    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ChatConversationScreen(
          conversationId: conversationId,
          title: conversation['workshop_name']?.toString() ?? 'Workshop Chat',
        ),
      ),
    );

    if (mounted) {
      _loadConversations();
    }
  }

  // Existing conversation card.
  Widget _buildConversationCard(Map<String, dynamic> conversation) {
    final workshopName =
        conversation['workshop_name']?.toString() ?? 'Workshop';

    final branchName = conversation['branch_name']?.toString() ?? '';

    final subject = conversation['subject']?.toString() ?? '';

    final status = conversation['status']?.toString() ?? 'OPEN';

    final isOpen = status == 'OPEN';

    return Card(
      elevation: 0,
      color: Colors.white,
      margin: const EdgeInsets.only(bottom: 13),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE5EAF0)),
      ),
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 12,
        ),
        leading: Container(
          width: 52,
          height: 52,
          decoration: BoxDecoration(
            color: const Color(0xFFEAF3FF),
            borderRadius: BorderRadius.circular(15),
          ),
          child: const Icon(
            Icons.directions_car_filled_rounded,
            color: Color(0xFF1565C0),
            size: 27,
          ),
        ),
        title: Text(
          workshopName,
          style: const TextStyle(
            fontWeight: FontWeight.bold,
            fontSize: 15,
            color: Color(0xFF102A43),
          ),
        ),
        subtitle: Padding(
          padding: const EdgeInsets.only(top: 7),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (branchName.isNotEmpty)
                Text(
                  branchName,
                  style: const TextStyle(color: Colors.blueGrey, fontSize: 12),
                ),
              const SizedBox(height: 5),
              Text(
                subject.isNotEmpty ? subject : 'Workshop conversation',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 13),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Icon(
                    Icons.circle,
                    size: 9,
                    color: isOpen ? Colors.green : Colors.grey,
                  ),
                  const SizedBox(width: 6),
                  Text(
                    isOpen ? 'Open' : 'Closed',
                    style: TextStyle(
                      fontSize: 12,
                      color: isOpen ? Colors.green : Colors.grey,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const Spacer(),
                  Text(
                    _formatDate(conversation['updated_at']?.toString()),
                    style: const TextStyle(
                      color: Colors.blueGrey,
                      fontSize: 11,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
        trailing: const Icon(
          Icons.arrow_forward_ios_rounded,
          size: 16,
          color: Color(0xFF1565C0),
        ),
        onTap: () => _openConversation(conversation),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      color: const Color(0xFFF5F7FB),
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'My Chats',
                  style: TextStyle(
                    fontSize: 24,
                    fontWeight: FontWeight.bold,
                    color: Color(0xFF102A43),
                  ),
                ),
              ),
              IconButton(
                onPressed: _loadConversations,
                icon: const Icon(
                  Icons.refresh_rounded,
                  color: Color(0xFF1565C0),
                ),
                tooltip: 'Refresh conversations',
              ),
            ],
          ),

          const SizedBox(height: 6),

          const Text(
            'Communicate with your selected workshops.',
            style: TextStyle(color: Colors.blueGrey, fontSize: 13),
          ),

          const SizedBox(height: 14),

          // New Chat button.
          Align(
            alignment: Alignment.centerRight,
            child: OutlinedButton.icon(
              onPressed: _isStartingChat ? null : _startNewChat,
              icon: _isStartingChat
                  ? const SizedBox(
                      width: 17,
                      height: 17,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.add_comment_rounded),
              label: const Text('New Chat'),
            ),
          ),

          const SizedBox(height: 18),

          Expanded(
            child: _isLoading
                ? const Center(child: CircularProgressIndicator())
                : _error != null
                ? Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(
                          Icons.error_outline,
                          color: Colors.redAccent,
                          size: 45,
                        ),
                        const SizedBox(height: 12),
                        const Text(
                          'Unable to load conversations.',
                          style: TextStyle(fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 8),
                        Text(
                          _error!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(fontSize: 12),
                        ),
                        const SizedBox(height: 15),
                        ElevatedButton(
                          onPressed: _loadConversations,
                          child: const Text('Try Again'),
                        ),
                      ],
                    ),
                  )
                : _conversations.isEmpty
                ? Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(
                          Icons.chat_bubble_outline_rounded,
                          size: 65,
                          color: Colors.blueGrey,
                        ),
                        const SizedBox(height: 15),
                        const Text(
                          'No conversations yet',
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF102A43),
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Select New Chat to contact a workshop.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                      ],
                    ),
                  )
                : RefreshIndicator(
                    onRefresh: _loadConversations,
                    child: ListView.builder(
                      physics: const AlwaysScrollableScrollPhysics(),
                      itemCount: _conversations.length,
                      itemBuilder: (context, index) {
                        return _buildConversationCard(_conversations[index]);
                      },
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}
