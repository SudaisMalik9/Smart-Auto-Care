import 'package:material_ui/material_ui.dart';

import '../services/workshop_service.dart';

const Color _revBlue = Color(0xFF1565C0);
const Color _revNavy = Color(0xFF102A43);
const Color _revBg = Color(0xFFF5F7FB);

class WorkshopReviewsScreen extends StatefulWidget {
  const WorkshopReviewsScreen({
    super.key,
    required this.workshopId,
    required this.workshopName,
    this.isPublic = true,
    this.canLeaveReview = false,
    this.currentCustomerId,
    this.initialSummary,
  });

  final int workshopId;
  final String workshopName;
  final bool isPublic;
  final bool canLeaveReview;
  final int? currentCustomerId;
  final Map<String, dynamic>? initialSummary;

  static Future<bool> showLeaveReviewDialog(
    BuildContext context, {
    required int workshopId,
    required String workshopName,
    int? appointmentId,
    int? repairJobId,
    int? branchId,
    int? existingReviewId,
    int initialRating = 5,
    String initialComment = '',
  }) async {
    final result = await showDialog<bool>(
      context: context,
      builder: (_) => _WorkshopReviewDialog(
        workshopId: workshopId,
        workshopName: workshopName,
        appointmentId: appointmentId,
        repairJobId: repairJobId,
        branchId: branchId,
        existingReviewId: existingReviewId,
        initialRating: initialRating,
        initialComment: initialComment,
      ),
    );
    return result == true;
  }

  @override
  State<WorkshopReviewsScreen> createState() => _WorkshopReviewsScreenState();
}

class _WorkshopReviewsScreenState extends State<WorkshopReviewsScreen> {
  double? _averageRating;
  int _reviewCount = 0;
  List<Map<String, dynamic>> _reviews = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialSummary != null) {
      _applySummary(widget.initialSummary!);
      _isLoading = false;
    } else {
      _loadReviews();
    }
  }

  void _applySummary(Map<String, dynamic> summary) {
    final rawAvg = summary['average_rating'];
    _averageRating = rawAvg is num
        ? rawAvg.toDouble()
        : double.tryParse(rawAvg?.toString() ?? '');
    _reviewCount = int.tryParse(summary['review_count']?.toString() ?? '') ?? 0;
    final rawList = summary['reviews'];
    _reviews = rawList is List
        ? rawList.map((e) => Map<String, dynamic>.from(e as Map)).toList()
        : <Map<String, dynamic>>[];
  }

  Future<void> _loadReviews() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final summary = await WorkshopService.getWorkshopReviews(
        widget.workshopId,
        isPublic: widget.isPublic,
      );
      if (!mounted) return;
      setState(() {
        _applySummary(summary);
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load workshop reviews: $error';
      });
    }
  }

  Future<void> _deleteReview(Map<String, dynamic> review) async {
    final id = int.tryParse(review['id']?.toString() ?? '');
    if (id == null) return;
    try {
      await WorkshopService.deleteWorkshopReview(id);
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Review deleted.')));
      await _loadReviews();
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to delete review: $error')),
      );
    }
  }

  Widget _buildStars(int rating) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: List.generate(5, (i) {
        return Icon(
          i < rating ? Icons.star_rounded : Icons.star_border_rounded,
          color: Colors.amber,
          size: 18,
        );
      }),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _revBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _revNavy,
        elevation: 0,
        title: Text(
          '${widget.workshopName} Reviews',
          style: const TextStyle(color: _revNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: _revBlue),
            onPressed: _loadReviews,
          ),
        ],
      ),
      floatingActionButton: widget.canLeaveReview
          ? FloatingActionButton.extended(
              onPressed: () async {
                final submitted =
                    await WorkshopReviewsScreen.showLeaveReviewDialog(
                      context,
                      workshopId: widget.workshopId,
                      workshopName: widget.workshopName,
                    );
                if (submitted && mounted) await _loadReviews();
              },
              backgroundColor: _revBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.rate_review_outlined),
              label: const Text('Leave a Review'),
            )
          : null,
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? Center(child: Text(_error!, textAlign: TextAlign.center))
          : RefreshIndicator(
              onRefresh: _loadReviews,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Card(
                    color: Colors.white,
                    elevation: 0,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(16),
                      side: const BorderSide(color: Color(0xFFE3EAF3)),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.all(18),
                      child: Row(
                        children: [
                          const Icon(
                            Icons.star_rounded,
                            color: Colors.amber,
                            size: 40,
                          ),
                          const SizedBox(width: 14),
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                _averageRating != null
                                    ? '${_averageRating!.toStringAsFixed(1)} / 5.0'
                                    : 'No ratings yet',
                                style: const TextStyle(
                                  fontSize: 22,
                                  fontWeight: FontWeight.bold,
                                  color: _revNavy,
                                ),
                              ),
                              Text(
                                '$_reviewCount review(s)',
                                style: const TextStyle(color: Colors.blueGrey),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  if (_reviews.isEmpty)
                    const Padding(
                      padding: EdgeInsets.only(top: 32),
                      child: Center(
                        child: Text(
                          'No customer reviews yet.',
                          style: TextStyle(color: Colors.blueGrey),
                        ),
                      ),
                    )
                  else
                    ..._reviews.map((rev) {
                      final rating =
                          int.tryParse(rev['rating']?.toString() ?? '') ?? 5;
                      final author =
                          rev['customer_name']?.toString().trim().isNotEmpty ==
                              true
                          ? rev['customer_name'].toString()
                          : rev['customer_username']?.toString() ?? 'Customer';
                      final comment = rev['comment']?.toString() ?? '';
                      final branch = rev['branch_name']?.toString() ?? '';
                      final customerId = int.tryParse(
                        rev['customer']?.toString() ?? '',
                      );
                      final reviewId = int.tryParse(
                        rev['id']?.toString() ?? '',
                      );
                      final isMine =
                          widget.currentCustomerId != null &&
                          customerId == widget.currentCustomerId;

                      return Card(
                        color: Colors.white,
                        elevation: 0,
                        margin: const EdgeInsets.only(bottom: 12),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(14),
                          side: const BorderSide(color: Color(0xFFE3EAF3)),
                        ),
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Expanded(
                                    child: Text(
                                      author,
                                      style: const TextStyle(
                                        fontWeight: FontWeight.bold,
                                        color: _revNavy,
                                      ),
                                    ),
                                  ),
                                  _buildStars(rating),
                                ],
                              ),
                              if (branch.isNotEmpty) ...[
                                const SizedBox(height: 4),
                                Text(
                                  branch,
                                  style: const TextStyle(
                                    fontSize: 12,
                                    color: Colors.blueGrey,
                                  ),
                                ),
                              ],
                              if (comment.isNotEmpty) ...[
                                const SizedBox(height: 8),
                                Text(comment),
                              ],
                              if (isMine && reviewId != null) ...[
                                const SizedBox(height: 8),
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.end,
                                  children: [
                                    TextButton(
                                      onPressed: () async {
                                        final updated =
                                            await WorkshopReviewsScreen.showLeaveReviewDialog(
                                              context,
                                              workshopId: widget.workshopId,
                                              workshopName: widget.workshopName,
                                              existingReviewId: reviewId,
                                              initialRating: rating,
                                              initialComment: comment,
                                            );
                                        if (updated && mounted) {
                                          await _loadReviews();
                                        }
                                      },
                                      child: const Text('Edit'),
                                    ),
                                    TextButton(
                                      onPressed: () => _deleteReview(rev),
                                      style: TextButton.styleFrom(
                                        foregroundColor: Colors.red,
                                      ),
                                      child: const Text('Delete'),
                                    ),
                                  ],
                                ),
                              ],
                            ],
                          ),
                        ),
                      );
                    }),
                ],
              ),
            ),
    );
  }
}

class _WorkshopReviewDialog extends StatefulWidget {
  const _WorkshopReviewDialog({
    required this.workshopId,
    required this.workshopName,
    this.appointmentId,
    this.repairJobId,
    this.branchId,
    this.existingReviewId,
    this.initialRating = 5,
    this.initialComment = '',
  });

  final int workshopId;
  final String workshopName;
  final int? appointmentId;
  final int? repairJobId;
  final int? branchId;
  final int? existingReviewId;
  final int initialRating;
  final String initialComment;

  @override
  State<_WorkshopReviewDialog> createState() => _WorkshopReviewDialogState();
}

class _WorkshopReviewDialogState extends State<_WorkshopReviewDialog> {
  late int _rating;
  late final TextEditingController _commentController;
  bool _isSubmitting = false;

  @override
  void initState() {
    super.initState();
    _rating = widget.initialRating.clamp(1, 5);
    _commentController = TextEditingController(text: widget.initialComment);
  }

  @override
  void dispose() {
    _commentController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() => _isSubmitting = true);
    try {
      if (widget.existingReviewId != null) {
        await WorkshopService.updateWorkshopReview(
          widget.existingReviewId!,
          rating: _rating,
          comment: _commentController.text.trim(),
        );
      } else {
        await WorkshopService.createWorkshopReview(
          workshopId: widget.workshopId,
          rating: _rating,
          comment: _commentController.text.trim(),
          appointmentId: widget.appointmentId,
          repairJobId: widget.repairJobId,
          branchId: widget.branchId,
        );
      }
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            widget.existingReviewId != null
                ? 'Review updated successfully.'
                : 'Thank you for reviewing ${widget.workshopName}!',
          ),
        ),
      );
      Navigator.pop(context, true);
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to submit review: $error')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(
        widget.existingReviewId != null
            ? 'Edit Review'
            : 'Rate ${widget.workshopName}',
      ),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: List.generate(5, (index) {
              final star = index + 1;
              return IconButton(
                onPressed: _isSubmitting
                    ? null
                    : () => setState(() => _rating = star),
                icon: Icon(
                  star <= _rating
                      ? Icons.star_rounded
                      : Icons.star_border_rounded,
                  color: Colors.amber,
                  size: 32,
                ),
              );
            }),
          ),
          const SizedBox(height: 10),
          TextFormField(
            controller: _commentController,
            maxLines: 3,
            decoration: const InputDecoration(
              labelText: 'Share your experience (optional)',
              border: OutlineInputBorder(),
            ),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          style: ElevatedButton.styleFrom(
            backgroundColor: _revBlue,
            foregroundColor: Colors.white,
          ),
          child: Text(_isSubmitting ? 'Saving...' : 'Submit Review'),
        ),
      ],
    );
  }
}
