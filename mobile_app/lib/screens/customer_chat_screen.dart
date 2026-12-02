
import 'package:material_ui/material_ui.dart';

import '../services/chat_service.dart';
import 'chat_conversation_screen.dart';

class CustomerChatScreen extends StatefulWidget {
  const CustomerChatScreen({super.key});

  @override
  State<CustomerChatScreen> createState() =>
      _CustomerChatScreenState();
}

class _CustomerChatScreenState extends State<CustomerChatScreen> {
  List<Map<String, dynamic>> _conversations = [];

  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadConversations();
  }

  Future<void> _loadConversations() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final conversations =
      await ChatService.getConversations();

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

  String _formatDate(String? value) {
    if (value == null) return '';

    final date = DateTime.tryParse(value);
    if (date == null) return '';

    final localDate = date.toLocal();

    return '${localDate.day}/${localDate.month}/${localDate.year}';
  }

  Future<void> _openConversation(
      Map<String, dynamic> conversation,
      ) async {
    final conversationId =
    int.tryParse(conversation['id'].toString());

    if (conversationId == null) return;

    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ChatConversationScreen(
          conversationId: conversationId,
          title: conversation['workshop_name']?.toString() ??
              'Workshop Chat',
        ),
      ),
    );

    if (mounted) {
      _loadConversations();
    }
  }

  Widget _buildConversationCard(
      Map<String, dynamic> conversation,
      ) {
    final workshopName =
        conversation['workshop_name']?.toString() ?? 'Workshop';

    final branchName =
        conversation['branch_name']?.toString() ?? '';

    final subject =
        conversation['subject']?.toString() ?? '';

    final status =
        conversation['status']?.toString() ?? 'OPEN';

    final isOpen = status == 'OPEN';

    return Card(
      elevation: 0,
      color: Colors.white,
      margin: const EdgeInsets.only(bottom: 13),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(
          color: Color(0xFFE5EAF0),
        ),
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
                  style: const TextStyle(
                    color: Colors.blueGrey,
                    fontSize: 12,
                  ),
                ),
              const SizedBox(height: 5),
              Text(
                subject.isNotEmpty
                    ? subject
                    : 'Workshop conversation',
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
                    _formatDate(
                      conversation['updated_at']?.toString(),
                    ),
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
            style: TextStyle(
              color: Colors.blueGrey,
              fontSize: 13,
            ),
          ),

          const SizedBox(height: 22),

          Expanded(
            child: _isLoading
                ? const Center(
              child: CircularProgressIndicator(),
            )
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
                    style: TextStyle(
                      fontWeight: FontWeight.w600,
                    ),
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
                    'Your workshop conversations will '
                        'appear here.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: Colors.blueGrey,
                    ),
                  ),
                ],
              ),
            )
                : RefreshIndicator(
              onRefresh: _loadConversations,
              child: ListView.builder(
                physics:
                const AlwaysScrollableScrollPhysics(),
                itemCount: _conversations.length,
                itemBuilder: (context, index) {
                  return _buildConversationCard(
                    _conversations[index],
                  );
                },
              ),
            ),
          ),
        ],
      ),
    );
  }
}
