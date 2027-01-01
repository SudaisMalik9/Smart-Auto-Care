import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../services/chat_service.dart';
import '../services/auth_service.dart';

class ChatConversationScreen extends StatefulWidget {
  final int conversationId;
  final String title;
  final List<Map<String, dynamic>>? initialMessages;

  const ChatConversationScreen({
    super.key,
    required this.conversationId,
    required this.title,
    this.initialMessages,
  });

  @override
  State<ChatConversationScreen> createState() => _ChatConversationScreenState();
}

class _ChatConversationScreenState extends State<ChatConversationScreen> {
  final TextEditingController _messageController = TextEditingController();

  final ScrollController _scrollController = ScrollController();

  List<Map<String, dynamic>> _messages = [];

  String _currentUserId = '';

  bool _isLoading = true;
  bool _isSending = false;
  String? _error;
  Timer? _pollTimer;

  @override
  void initState() {
    super.initState();
    if (widget.initialMessages != null) {
      _messages = widget.initialMessages!
          .map((m) => Map<String, dynamic>.from(m))
          .toList();
      _isLoading = false;
    } else {
      _loadProfile();
      _loadMessages();
      if (!WidgetsBinding.instance.runtimeType.toString().contains('Test')) {
        _pollTimer = Timer.periodic(
          const Duration(seconds: 8),
          (_) => _loadMessages(silent: true),
        );
      }
    }
  }

  Future<void> _loadProfile() async {
    try {
      final profile = await AuthService.getProfile();

      if (!mounted) return;

      setState(() {
        _currentUserId = profile['id'].toString();
      });
    } catch (_) {
      // Messages can still load if profile retrieval fails.
    }
  }

  Future<void> _loadMessages({bool silent = false}) async {
    if (!silent) {
      setState(() {
        _isLoading = _messages.isEmpty;
        _error = null;
      });
    }

    try {
      final messages = await ChatService.getMessages(widget.conversationId);

      if (!mounted) return;

      final hadCount = _messages.length;
      setState(() {
        _messages = messages;
        _isLoading = false;
        _error = null;
      });

      if (!silent || messages.length > hadCount) {
        _scrollToBottom();
      }
    } catch (e) {
      if (!mounted || silent) return;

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
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _sendMessage() async {
    final content = _messageController.text.trim();

    if (content.isEmpty || _isSending) return;

    setState(() => _isSending = true);

    try {
      final created = await ChatService.sendMessage(
        conversationId: widget.conversationId,
        content: content,
      );

      if (!mounted) return;
      _messageController.clear();
      setState(() {
        _messages.add(created);
        _isSending = false;
      });
      _scrollToBottom();
    } catch (e) {
      if (!mounted) return;
      setState(() => _isSending = false);
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Message could not be sent: $e')));
    }
  }

  String _formatTime(String? value) {
    if (value == null) return '';

    final date = DateTime.tryParse(value);
    if (date == null) return '';

    final local = date.toLocal();

    final hour = local.hour % 12 == 0 ? 12 : local.hour % 12;
    final minute = local.minute.toString().padLeft(2, '0');
    final period = local.hour >= 12 ? 'PM' : 'AM';

    return '$hour:$minute $period';
  }

  Widget _buildMessage(Map<String, dynamic> message) {
    final senderId = message['sender']?.toString() ?? '';
    final senderName = message['sender_name']?.toString() ?? 'User';

    final isMine = _currentUserId.isNotEmpty && senderId == _currentUserId;

    return Align(
      alignment: isMine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * 0.72,
        ),
        margin: const EdgeInsets.symmetric(vertical: 6, horizontal: 12),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: isMine ? const Color(0xFF1565C0) : Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: isMine ? null : Border.all(color: const Color(0xFFE5EAF0)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (!isMine)
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text(
                  senderName,
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    color: Color(0xFF1565C0),
                    fontSize: 12,
                  ),
                ),
              ),
            Text(
              message['content']?.toString() ?? '',
              style: TextStyle(
                color: isMine ? Colors.white : Colors.black87,
                fontSize: 15,
              ),
            ),
            const SizedBox(height: 5),
            Text(
              _formatTime(message['created_at']?.toString()),
              style: TextStyle(
                fontSize: 10,
                color: isMine ? Colors.white70 : Colors.blueGrey,
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _messageController.dispose();
    _scrollController.dispose();
    super.dispose();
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
            icon: const Icon(Icons.refresh_rounded),
            tooltip: 'Refresh messages',
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: _isLoading
                  ? const Center(child: CircularProgressIndicator())
                  : _error != null
                  ? Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text('Unable to load messages.'),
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
                        physics: const AlwaysScrollableScrollPhysics(),
                        padding: const EdgeInsets.symmetric(vertical: 16),
                        itemCount: _messages.isEmpty ? 1 : _messages.length,
                        itemBuilder: (context, index) {
                          if (_messages.isEmpty) {
                            return const Padding(
                              padding: EdgeInsets.only(top: 160),
                              child: Center(
                                child: Text(
                                  'Start your conversation!',
                                  style: TextStyle(color: Colors.blueGrey),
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
                      decoration: InputDecoration(
                        hintText: 'Type a message...',
                        filled: true,
                        fillColor: const Color(0xFFF5F7FB),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(25),
                          borderSide: BorderSide.none,
                        ),
                        contentPadding: const EdgeInsets.symmetric(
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
                            height: 22,
                            width: 22,
                            child: CircularProgressIndicator(strokeWidth: 2),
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
