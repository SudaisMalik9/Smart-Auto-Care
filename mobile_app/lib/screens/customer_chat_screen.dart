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
  List<Map<String, dynamic>> _workshops = [];

  bool _isLoading = true;
  bool _isStartingChat = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final results = await Future.wait([
        ChatService.getConversations(),
        ChatService.getWorkshops(),
      ]);

      if (!mounted) return;

      setState(() {
        _conversations = results[0]
            .map((item) => Map<String, dynamic>.from(item))
            .toList();

        _workshops = results[1]
            .map((item) => Map<String, dynamic>.from(item))
            .toList();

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

  Future<void> _startNewChat() async {
    final selectedWorkshop = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      builder: (sheetContext) {
        return SafeArea(
          child: SizedBox(
            height: 480,
            child: Column(
              children: [
                const Padding(
                  padding: EdgeInsets.all(18),
                  child: Text(
                    'Select a Workshop',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                  ),
                ),
                const Divider(height: 1),
                Expanded(
                  child: _workshops.isEmpty
                      ? const Center(
                          child: Text('No active workshops available.'),
                        )
                      : ListView.builder(
                          itemCount: _workshops.length,
                          itemBuilder: (context, index) {
                            final workshop = _workshops[index];

                            return ListTile(
                              leading: const CircleAvatar(
                                child: Icon(Icons.build_outlined),
                              ),
                              title: Text(
                                workshop['name']?.toString() ?? 'Workshop',
                              ),
                              subtitle: Text(
                                workshop['phone']?.toString() ?? '',
                              ),
                              trailing: const Icon(
                                Icons.arrow_forward_ios,
                                size: 16,
                              ),
                              onTap: () {
                                Navigator.pop(sheetContext, workshop);
                              },
                            );
                          },
                        ),
                ),
              ],
            ),
          ),
        );
      },
    );

    if (selectedWorkshop == null || !mounted) return;

    final workshopId = int.tryParse(selectedWorkshop['id'].toString());

    if (workshopId == null) {
      return;
    }

    setState(() => _isStartingChat = true);

    try {
      final response = await ChatService.startConversation(workshopId);

      final conversation = Map<String, dynamic>.from(response);

      if (!mounted) return;

      await _openConversation(conversation);
      await _loadData();
    } catch (e) {
      if (!mounted) return;

      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Unable to start chat: $e')));
    } finally {
      if (mounted) {
        setState(() => _isStartingChat = false);
      }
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
          title: conversation['workshop_name']?.toString() ?? 'Workshop',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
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
                    fontSize: 25,
                    fontWeight: FontWeight.bold,
                    color: Color(0xFF102A43),
                  ),
                ),
              ),
              IconButton(
                onPressed: _loadData,
                icon: const Icon(Icons.refresh),
                tooltip: 'Refresh chats',
              ),
              ElevatedButton.icon(
                onPressed: _isStartingChat ? null : _startNewChat,
                icon: const Icon(Icons.add),
                label: const Text('New Chat'),
              ),
            ],
          ),

          const SizedBox(height: 8),

          const Text(
            'Communicate directly with your selected workshops.',
            style: TextStyle(color: Colors.blueGrey),
          ),

          const SizedBox(height: 20),

          Expanded(
            child: _isStartingChat
                ? const Center(child: CircularProgressIndicator())
                : _isLoading
                ? const Center(child: CircularProgressIndicator())
                : _error != null
                ? Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(_error!, textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        ElevatedButton(
                          onPressed: _loadData,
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
                          Icons.chat_bubble_outline,
                          size: 65,
                          color: Colors.blueGrey,
                        ),
                        const SizedBox(height: 15),
                        const Text(
                          'No conversations yet',
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Start a chat with a workshop.',
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                        const SizedBox(height: 16),
                        ElevatedButton.icon(
                          onPressed: _startNewChat,
                          icon: const Icon(Icons.add),
                          label: const Text('Start New Chat'),
                        ),
                      ],
                    ),
                  )
                : RefreshIndicator(
                    onRefresh: _loadData,
                    child: ListView.separated(
                      itemCount: _conversations.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 10),
                      itemBuilder: (context, index) {
                        final conversation = _conversations[index];

                        final lastMessage = conversation['last_message'];

                        final preview = lastMessage is Map
                            ? lastMessage['text']?.toString()
                            : null;

                        return Card(
                          elevation: 0,
                          color: Colors.white,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                            side: const BorderSide(color: Color(0xFFE5EAF0)),
                          ),
                          child: ListTile(
                            contentPadding: const EdgeInsets.all(14),
                            leading: const CircleAvatar(
                              backgroundColor: Color(0xFFEAF3FF),
                              child: Icon(
                                Icons.business,
                                color: Color(0xFF1565C0),
                              ),
                            ),
                            title: Text(
                              conversation['workshop_name']?.toString() ??
                                  'Workshop',
                              style: const TextStyle(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            subtitle: Text(
                              preview ?? 'No messages yet',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            trailing: const Icon(
                              Icons.arrow_forward_ios,
                              size: 16,
                            ),
                            onTap: () => _openConversation(conversation),
                          ),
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
