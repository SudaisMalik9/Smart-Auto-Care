import 'package:material_ui/material_ui.dart';

import '../services/chat_service.dart';
import 'chat_conversation_screen.dart';

class WorkshopChatScreen extends StatefulWidget {
  const WorkshopChatScreen({
    super.key,
    this.showAppBar = false,
    this.initialConversations,
  });

  final bool showAppBar;
  final List<Map<String, dynamic>>? initialConversations;

  @override
  State<WorkshopChatScreen> createState() => _WorkshopChatScreenState();
}

class _WorkshopChatScreenState extends State<WorkshopChatScreen> {
  List<Map<String, dynamic>> _conversations = [];

  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialConversations != null) {
      _conversations = widget.initialConversations!
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      _isLoading = false;
    } else {
      _loadConversations();
    }
  }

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

  Future<void> _openConversation(Map<String, dynamic> conversation) async {
    final conversationId = int.tryParse(conversation['id'].toString());

    if (conversationId == null) return;

    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ChatConversationScreen(
          conversationId: conversationId,
          title: conversation['customer_name']?.toString() ?? 'Customer Chat',
        ),
      ),
    );

    if (mounted) {
      _loadConversations();
    }
  }

  Widget _buildConversationCard(Map<String, dynamic> conversation) {
    final customerName =
        conversation['customer_name']?.toString() ?? 'Customer';

    final branchName = conversation['branch_name']?.toString() ?? '';

    final workshopName = conversation['workshop_name']?.toString() ?? '';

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
            Icons.person_outline_rounded,
            color: Color(0xFF1565C0),
            size: 28,
          ),
        ),
        title: Text(
          customerName,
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
              if (workshopName.isNotEmpty)
                Text(
                  workshopName,
                  style: const TextStyle(fontSize: 12, color: Colors.blueGrey),
                ),
              if (branchName.isNotEmpty)
                Text(
                  branchName,
                  style: const TextStyle(fontSize: 12, color: Colors.blueGrey),
                ),
              const SizedBox(height: 6),
              Text(
                subject.isNotEmpty ? subject : 'Customer conversation',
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
                      fontWeight: FontWeight.w600,
                      color: isOpen ? Colors.green : Colors.grey,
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
    final content = Container(
      color: const Color(0xFFF5F7FB),
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (!widget.showAppBar) ...[
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Customer Chats',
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
                  tooltip: 'Refresh chats',
                ),
              ],
            ),
            const SizedBox(height: 6),
          ],

          const Text(
            'View customer conversations and respond to enquiries.',
            style: TextStyle(color: Colors.blueGrey, fontSize: 13),
          ),

          const SizedBox(height: 22),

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
                          size: 45,
                          color: Colors.redAccent,
                        ),
                        const SizedBox(height: 12),
                        const Text('Unable to load customer chats.'),
                        const SizedBox(height: 12),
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
                          'No customer conversations yet',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF102A43),
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'New customer messages will appear here.',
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

    if (!widget.showAppBar) {
      return content;
    }

    return Scaffold(
      backgroundColor: const Color(0xFFF5F7FB),
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF102A43),
        elevation: 0,
        title: const Text(
          'Customer Chats',
          style: TextStyle(
            color: Color(0xFF102A43),
            fontWeight: FontWeight.bold,
          ),
        ),
        actions: [
          IconButton(
            onPressed: _loadConversations,
            icon: const Icon(Icons.refresh_rounded, color: Color(0xFF1565C0)),
            tooltip: 'Refresh chats',
          ),
        ],
      ),
      body: content,
    );
  }
}
