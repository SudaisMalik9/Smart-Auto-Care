import 'package:material_ui/material_ui.dart';

import '../services/notification_service.dart';
import 'chat_conversation_screen.dart';
import 'invoices_screen.dart';
import 'maintenance_reminders_screen.dart';
import 'roadside_assistance_screen.dart';

const Color _notifBlue = Color(0xFF1565C0);
const Color _notifNavy = Color(0xFF102A43);
const Color _notifBg = Color(0xFFF5F7FB);

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key, this.initialNotifications});

  final List<Map<String, dynamic>>? initialNotifications;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<Map<String, dynamic>> _notifications = [];
  bool _isLoading = true;
  bool _isMarkingAll = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialNotifications != null) {
      _notifications = widget.initialNotifications!
          .map((item) => Map<String, dynamic>.from(item))
          .toList();
      _isLoading = false;
    } else {
      _loadNotifications();
    }
  }

  Future<void> _loadNotifications() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final items = await NotificationService.getNotifications();
      if (!mounted) return;
      setState(() {
        _notifications = items;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load notifications: $error';
      });
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _markAsRead(Map<String, dynamic> notification) async {
    final id = int.tryParse(notification['id']?.toString() ?? '');
    if (id == null || notification['is_read'] == true) return;

    if (widget.initialNotifications != null) {
      setState(() => notification['is_read'] = true);
      return;
    }

    try {
      await NotificationService.markAsRead(id);
      if (!mounted) return;
      setState(() => notification['is_read'] = true);
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to mark notification as read: $error');
    }
  }

  Future<void> _markAllAsRead() async {
    if (widget.initialNotifications != null) {
      setState(() {
        for (final item in _notifications) {
          item['is_read'] = true;
        }
      });
      return;
    }

    setState(() => _isMarkingAll = true);
    try {
      await NotificationService.markAllAsRead();
      if (!mounted) return;
      setState(() {
        for (final item in _notifications) {
          item['is_read'] = true;
        }
        _isMarkingAll = false;
      });
      _showMessage('All notifications marked as read.');
    } catch (error) {
      if (!mounted) return;
      setState(() => _isMarkingAll = false);
      _showMessage('Failed to mark all as read: $error');
    }
  }

  Future<void> _deleteNotification(Map<String, dynamic> notification) async {
    final id = int.tryParse(notification['id']?.toString() ?? '');
    if (id == null) return;

    if (widget.initialNotifications != null) {
      setState(() => _notifications.remove(notification));
      return;
    }

    try {
      await NotificationService.deleteNotification(id);
      if (!mounted) return;
      setState(() => _notifications.remove(notification));
    } catch (error) {
      if (!mounted) return;
      _showMessage('Unable to delete notification: $error');
    }
  }

  int? _extractChatConversationId(Map<String, dynamic> notification) {
    final url = notification['related_url']?.toString().trim() ?? '';
    final match = RegExp(r'^/chat/conversations/(\d+)/messages/?$')
        .firstMatch(url);
    if (match == null) return null;
    return int.tryParse(match.group(1) ?? '');
  }

  Future<void> _openChatFromNotification(
    Map<String, dynamic> notification,
    int conversationId,
  ) async {
    await _markAsRead(notification);
    if (!mounted) return;
    final rawMsg = notification['message']?.toString() ?? '';
    final senderTitle = rawMsg.contains(': ')
        ? rawMsg.split(': ').first.trim()
        : (notification['title']?.toString() ?? 'Chat');
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ChatConversationScreen(
          conversationId: conversationId,
          title: senderTitle.isNotEmpty ? senderTitle : 'Chat #$conversationId',
        ),
      ),
    );
  }

  Future<void> _handleNotificationTap(Map<String, dynamic> notification) async {
    final chatConvId = _extractChatConversationId(notification);
    if (chatConvId != null) {
      await _openChatFromNotification(notification, chatConvId);
      return;
    }

    await _markAsRead(notification);
    if (!mounted) return;

    final type = (notification['notification_type']?.toString() ?? '')
        .toUpperCase();
    switch (type) {
      case 'MAINTENANCE_REMINDER':
        Navigator.push(
          context,
          MaterialPageRoute(builder: (_) => const MaintenanceRemindersScreen()),
        );
        break;
      case 'INVOICE':
      case 'PAYMENT':
        Navigator.push(
          context,
          MaterialPageRoute(builder: (_) => const InvoicesScreen()),
        );
        break;
      case 'ASSISTANCE':
        Navigator.push(
          context,
          MaterialPageRoute(builder: (_) => const RoadsideAssistanceScreen()),
        );
        break;
      default:
        break;
    }
  }

  IconData _iconForType(String type, {bool isChat = false}) {
    if (isChat) return Icons.chat_bubble_outline_rounded;
    switch (type.toUpperCase()) {
      case 'APPOINTMENT':
        return Icons.calendar_month_outlined;
      case 'REPAIR':
      case 'REPAIR_UPDATE':
      case 'CUSTOMER_APPROVAL':
        return Icons.build_circle_outlined;
      case 'MAINTENANCE_REMINDER':
        return Icons.alarm_on_rounded;
      case 'INVOICE':
      case 'PAYMENT':
        return Icons.receipt_long_outlined;
      case 'CHAT':
        return Icons.chat_bubble_outline_rounded;
      case 'ASSISTANCE':
        return Icons.sos_rounded;
      default:
        return Icons.notifications_outlined;
    }
  }

  String _formatDate(String? iso) {
    if (iso == null || iso.isEmpty) return '';
    final dt = DateTime.tryParse(iso)?.toLocal();
    if (dt == null) return iso;
    final hh = dt.hour.toString().padLeft(2, '0');
    final mm = dt.minute.toString().padLeft(2, '0');
    return '${dt.day}/${dt.month}/${dt.year} $hh:$mm';
  }

  @override
  Widget build(BuildContext context) {
    final hasUnread = _notifications.any((item) => item['is_read'] != true);

    return Scaffold(
      backgroundColor: _notifBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _notifNavy,
        elevation: 0,
        title: const Text(
          'Notifications',
          style: TextStyle(color: _notifNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          if (hasUnread)
            TextButton(
              onPressed: _isMarkingAll ? null : _markAllAsRead,
              child: const Text('Mark all read'),
            ),
        ],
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
                      onPressed: _loadNotifications,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            )
          : RefreshIndicator(
              onRefresh: _loadNotifications,
              child: _notifications.isEmpty
                  ? ListView(
                      padding: const EdgeInsets.all(24),
                      children: const [
                        SizedBox(height: 80),
                        Icon(
                          Icons.notifications_none_rounded,
                          size: 64,
                          color: Colors.blueGrey,
                        ),
                        SizedBox(height: 12),
                        Text(
                          'No notifications yet.',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: _notifNavy,
                          ),
                        ),
                        SizedBox(height: 6),
                        Text(
                          'Updates on bookings, repairs, invoices, and messages will appear here.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                      ],
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(16),
                      itemCount: _notifications.length,
                      itemBuilder: (context, index) {
                        final item = _notifications[index];
                        final isRead = item['is_read'] == true;
                        final title =
                            item['title']?.toString() ?? 'Notification';
                        final message = item['message']?.toString() ?? '';
                        final type =
                            item['notification_type']?.toString() ?? '';
                        final chatConvId = _extractChatConversationId(item);
                        final timestamp = _formatDate(
                          item['created_at']?.toString(),
                        );

                        return Card(
                          elevation: 0,
                          color: isRead
                              ? Colors.white
                              : const Color(0xFFEAF3FF),
                          margin: const EdgeInsets.only(bottom: 12),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                            side: BorderSide(
                              color: isRead
                                  ? const Color(0xFFE3EAF3)
                                  : _notifBlue.withValues(alpha: 0.3),
                            ),
                          ),
                          child: ListTile(
                            onTap: () => _handleNotificationTap(item),
                            leading: CircleAvatar(
                              backgroundColor: _notifBlue.withValues(
                                alpha: 0.12,
                              ),
                              child: Icon(
                                _iconForType(type, isChat: chatConvId != null),
                                color: _notifBlue,
                              ),
                            ),
                            title: Text(
                              title,
                              style: TextStyle(
                                fontWeight: isRead
                                    ? FontWeight.w500
                                    : FontWeight.bold,
                                color: _notifNavy,
                              ),
                            ),
                            subtitle: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                if (message.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    message,
                                    style: const TextStyle(
                                      color: Colors.blueGrey,
                                    ),
                                  ),
                                ],
                                if (timestamp.isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    timestamp,
                                    style: const TextStyle(
                                      fontSize: 11,
                                      color: Colors.grey,
                                    ),
                                  ),
                                ],
                                if (chatConvId != null || !isRead) ...[
                                  const SizedBox(height: 6),
                                  Wrap(
                                    spacing: 8,
                                    children: [
                                      if (chatConvId != null)
                                        TextButton.icon(
                                          style: TextButton.styleFrom(
                                            padding: const EdgeInsets.symmetric(
                                              horizontal: 8,
                                              vertical: 2,
                                            ),
                                            minimumSize: Size.zero,
                                            tapTargetSize: MaterialTapTargetSize
                                                .shrinkWrap,
                                          ),
                                          onPressed: () =>
                                              _openChatFromNotification(
                                                item,
                                                chatConvId,
                                              ),
                                          icon: const Icon(
                                            Icons.reply_rounded,
                                            size: 16,
                                          ),
                                          label: const Text('Reply'),
                                        ),
                                      if (!isRead)
                                        TextButton.icon(
                                          style: TextButton.styleFrom(
                                            padding: const EdgeInsets.symmetric(
                                              horizontal: 8,
                                              vertical: 2,
                                            ),
                                            minimumSize: Size.zero,
                                            tapTargetSize: MaterialTapTargetSize
                                                .shrinkWrap,
                                          ),
                                          onPressed: () => _markAsRead(item),
                                          icon: const Icon(
                                            Icons.done_all_rounded,
                                            size: 16,
                                          ),
                                          label: const Text('Mark read'),
                                        ),
                                    ],
                                  ),
                                ],
                              ],
                            ),
                            trailing: IconButton(
                              tooltip: 'Delete notification',
                              icon: const Icon(
                                Icons.delete_outline,
                                color: Colors.blueGrey,
                                size: 20,
                              ),
                              onPressed: () => _deleteNotification(item),
                            ),
                          ),
                        );
                      },
                    ),
            ),
    );
  }
}
