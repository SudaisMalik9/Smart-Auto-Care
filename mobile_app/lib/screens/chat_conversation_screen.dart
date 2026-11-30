
import 'package:material_ui/material_ui.dart';

import '../services/chat_service.dart';
import '../services/auth_service.dart';

class ChatConversationScreen extends StatefulWidget {
  final int conversationId;
  final String title;

  const ChatConversationScreen({
    super.key,
    required this.conversationId,
    required this.title,
  });

  @override
  State<ChatConversationScreen> createState() =>
      _ChatConversationScreenState();
}

class _ChatConversationScreenState
    extends State<ChatConversationScreen> {
  final TextEditingController _messageController =
  TextEditingController();

  final ScrollController _scrollController = ScrollController();

  List<Map<String, dynamic>> _messages = [];

  bool _isLoading = true;
  bool _isSending = false;

  String _currentUsername = '';
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadProfile();
    _loadMessages();
  }

  Future<void> _loadProfile() async {
    try {
      final profile = await AuthService.getProfile();

      if (mounted) {
        setState(() {
          _currentUsername = profile['username']?.toString() ?? '';
        });
      }
    } catch (_) {
      // Messages can still be displayed if profile loading fails.
    }
  }

  Future<void> _loadMessages() async {
    try {
      if (mounted) {
        setState(() {
          _isLoading = true;
          _error = null;
        });
      }

      final response = await ChatService.getMessages(
        widget.conversationId,
      );

      if (!mounted) return;

      setState(() {
        _messages = response
            .map((item) => Map<String, dynamic>.from(item))
            .toList();

        _isLoading = false;
      });

      _scrollToBottom();
    } catch (e) {
      if (!mounted) return;

      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _sendMessage() async {
    final text = _messageController.text.trim();

    if (text.isEmpty || _isSending) return;

    setState(() => _isSending = true);

    try {
      await ChatService.sendMessage(
        widget.conversationId,
        text,
      );

      _messageController.clear();

      await _loadMessages();

    } catch (e) {
      if (!mounted) return;

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Message could not be sent: $e'),
        ),
      );
    } finally {
      if (mounted) {
        setState(() => _isSending = false);
      }
    }
  }

  @override
  void dispose() {
    _messageController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  Widget _buildMessage(Map<String, dynamic> message) {
    final sender = message['sender_username']?.toString() ?? '';
    final isMine = sender == _currentUsername;

    final messageText = message['text']?.toString() ?? '';

    return Align(
      alignment:
      isMine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * 0.72,
        ),
        margin: const EdgeInsets.symmetric(
          vertical: 6,
          horizontal: 12,
        ),
        padding: const EdgeInsets.all(13),
        decoration: BoxDecoration(
          color: isMine
              ? const Color(0xFF1565C0)
              : Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: isMine
              ? null
              : Border.all(color: const Color(0xFFE5EAF0)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (!isMine)
              Padding(
                padding: const EdgeInsets.only(bottom: 5),
                child: Text(
                  sender,
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 12,
                    color: Color(0xFF1565C0),
                  ),
                ),
              ),
            Text(
              messageText,
              style: TextStyle(
                color: isMine ? Colors.white : Colors.black87,
                fontSize: 15,
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF5F7FB),
      appBar: AppBar(
        title: Text(widget.title),
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF102A43),
        elevation: 0,
        actions: [
          IconButton(
            onPressed: _loadMessages,
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh messages',
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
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
                    Text(_error!),
                    const SizedBox(height: 12),
                    ElevatedButton(
                      onPressed: _loadMessages,
                      child: const Text('Try Again'),
                    ),
                  ],
                ),
              )
                  : RefreshIndicator(
                onRefresh: _loadMessages,
                child: ListView.builder(
                  controller: _scrollController,
                  physics:
                  const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.symmetric(
                    vertical: 16,
                  ),
                  itemCount: _messages.isEmpty
                      ? 1
                      : _messages.length,
                  itemBuilder: (context, index) {
                    if (_messages.isEmpty) {
                      return const Padding(
                        padding: EdgeInsets.only(top: 180),
                        child: Center(
                          child: Text(
                            'Start your conversation!',
                            style: TextStyle(
                              color: Colors.blueGrey,
                            ),
                          ),
                        ),
                      );
                    }

                    return _buildMessage(_messages[index]);
                  },
                ),
              ),
            ),

            Container(
              padding: const EdgeInsets.all(12),
              color: Colors.white,
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _messageController,
                      minLines: 1,
                      maxLines: 4,
                      textInputAction: TextInputAction.newline,
                      decoration: InputDecoration(
                        hintText: 'Type a message...',
                        filled: true,
                        fillColor: const Color(0xFFF5F7FB),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(25),
                          borderSide: BorderSide.none,
                        ),
                        contentPadding:
                        const EdgeInsets.symmetric(
                          horizontal: 18,
                          vertical: 12,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton(
                    onPressed: _isSending ? null : _sendMessage,
                    icon: _isSending
                        ? const SizedBox(
                      width: 22,
                      height: 22,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                      ),
                    )
                        : const Icon(
                      Icons.send_rounded,
                      color: Color(0xFF1565C0),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
