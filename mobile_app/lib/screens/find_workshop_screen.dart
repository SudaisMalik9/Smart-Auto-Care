import 'package:material_ui/material_ui.dart';

import '../services/chat_service.dart';
import '../services/workshop_service.dart';
import 'book_service_screen.dart';
import 'chat_conversation_screen.dart';
import 'workshop_reviews_screen.dart';

const Color workshopBlue = Color(0xFF1565C0);
const Color workshopNavy = Color(0xFF102A43);
const Color workshopBackground = Color(0xFFF5F7FB);

class FindWorkshopScreen extends StatefulWidget {
  const FindWorkshopScreen({super.key});

  @override
  State<FindWorkshopScreen> createState() => _FindWorkshopScreenState();
}

class _FindWorkshopScreenState extends State<FindWorkshopScreen> {
  final TextEditingController _searchController = TextEditingController();

  String _selectedCity = 'All';
  bool _isLoading = true;
  String? _error;

  List<Map<String, dynamic>> _branches = [];

  @override
  void initState() {
    super.initState();
    _loadBranches();
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadBranches() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final branches = await WorkshopService.getPublicBranches();
      if (!mounted) return;

      setState(() {
        _branches = branches;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load workshops: $error';
      });
    }
  }

  List<String> get _cities {
    final unique = <String>{};
    for (final branch in _branches) {
      final city = branch['city']?.toString().trim() ?? '';
      if (city.isNotEmpty) {
        unique.add(city);
      }
    }
    final sorted = unique.toList()..sort();
    return ['All', ...sorted];
  }

  List<String> _extractServiceNames(Map<String, dynamic> branch) {
    final raw = branch['services'];
    if (raw is! List) return const [];
    return raw
        .map((item) => item is Map ? (item['name']?.toString() ?? '') : '')
        .where((name) => name.isNotEmpty)
        .toList();
  }

  List<Map<String, dynamic>> get _filteredBranches {
    final query = _searchController.text.toLowerCase().trim();

    return _branches.where((branch) {
      final workshopName = (branch['workshop_name']?.toString() ?? '')
          .toLowerCase();
      final branchName = (branch['name']?.toString() ?? '').toLowerCase();
      final city = (branch['city']?.toString() ?? '').toLowerCase();
      final address = (branch['address']?.toString() ?? '').toLowerCase();
      final services = _extractServiceNames(branch);

      final matchesSearch =
          query.isEmpty ||
          workshopName.contains(query) ||
          branchName.contains(query) ||
          city.contains(query) ||
          address.contains(query) ||
          services.any((service) => service.toLowerCase().contains(query));

      final matchesCity =
          _selectedCity == 'All' ||
          (branch['city']?.toString().trim() ?? '') == _selectedCity;

      return matchesSearch && matchesCity;
    }).toList();
  }

  String _branchTitle(Map<String, dynamic> branch) {
    final workshopName = branch['workshop_name']?.toString() ?? 'Workshop';
    final branchName = branch['name']?.toString() ?? '';
    return branchName.isNotEmpty ? '$workshopName - $branchName' : workshopName;
  }

  String _branchLocation(Map<String, dynamic> branch) {
    final address = branch['address']?.toString().trim() ?? '';
    final city = branch['city']?.toString().trim() ?? '';
    final parts = [if (address.isNotEmpty) address, if (city.isNotEmpty) city];
    return parts.isNotEmpty ? parts.join(', ') : 'Location not provided';
  }

  String _startingPriceLabel(Map<String, dynamic> branch) {
    final minPrice = branch['min_price'];
    if (minPrice == null || minPrice.toString().isEmpty) {
      return 'Contact for pricing';
    }
    return 'From Rs. $minPrice';
  }

  Future<void> _startChatWithWorkshop(
    Map<String, dynamic> branch,
    BuildContext sheetContext,
  ) async {
    final branchId = int.tryParse(branch['id']?.toString() ?? '');
    if (branchId == null) return;

    Navigator.pop(sheetContext);

    try {
      final conversation = await ChatService.startConversation(
        branchId: branchId,
        subject: 'Service enquiry',
      );
      final conversationId = int.tryParse(conversation['id']?.toString() ?? '');
      if (!mounted || conversationId == null) return;

      await Navigator.push<void>(
        context,
        MaterialPageRoute(
          builder: (context) => ChatConversationScreen(
            conversationId: conversationId,
            title: _branchTitle(branch),
          ),
        ),
      );
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Unable to start chat: $error')));
    }
  }

  Future<void> _openBookingScreen(
    Map<String, dynamic> branch,
    BuildContext sheetContext,
  ) async {
    Navigator.pop(sheetContext);

    final branchId = int.tryParse(branch['id']?.toString() ?? '');
    final booking = await Navigator.push<Map<String, dynamic>>(
      context,
      MaterialPageRoute(
        builder: (context) => BookServiceScreen(
          branchId: branchId,
          workshopName: _branchTitle(branch),
          workshopLocation: _branchLocation(branch),
        ),
      ),
    );

    if (!mounted || booking == null) return;

    Navigator.pop(context, booking);
  }

  void _showWorkshopDetails(Map<String, dynamic> branch) {
    final services = _extractServiceNames(branch);
    final phone = branch['phone']?.toString().trim() ?? '';
    final email = branch['email']?.toString().trim() ?? '';
    final serviceCount = branch['service_count']?.toString() ?? '0';

    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      backgroundColor: Colors.white,
      builder: (sheetContext) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(22, 10, 22, 25),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    _workshopIcon(),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Text(
                        _branchTitle(branch),
                        style: const TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                          color: workshopNavy,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                _detailRow(Icons.location_on_outlined, _branchLocation(branch)),
                if (phone.isNotEmpty) _detailRow(Icons.phone_outlined, phone),
                if (email.isNotEmpty) _detailRow(Icons.email_outlined, email),
                _detailRow(
                  Icons.build_circle_outlined,
                  '$serviceCount active service(s)',
                ),
                if (services.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  const Text(
                    'Available Services',
                    style: TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.bold,
                      color: workshopNavy,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: services.map((service) {
                      return Chip(
                        label: Text(service),
                        backgroundColor: const Color(0xFFEAF3FF),
                        side: BorderSide.none,
                      );
                    }).toList(),
                  ),
                ],
                const SizedBox(height: 16),
                Text(
                  _startingPriceLabel(branch),
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: workshopBlue,
                  ),
                ),
                const SizedBox(height: 20),
                SizedBox(
                  width: double.infinity,
                  height: 52,
                  child: ElevatedButton.icon(
                    onPressed: () => _openBookingScreen(branch, sheetContext),
                    icon: const Icon(Icons.calendar_month),
                    label: const Text('Book Service'),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: workshopBlue,
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: OutlinedButton.icon(
                    onPressed: () =>
                        _startChatWithWorkshop(branch, sheetContext),
                    icon: const Icon(Icons.chat_bubble_outline_rounded),
                    label: const Text('Chat with Workshop'),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: workshopBlue,
                      side: const BorderSide(color: workshopBlue),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                  ),
                ),
                if (int.tryParse(branch['workshop']?.toString() ?? '') !=
                    null) ...[
                  const SizedBox(height: 10),
                  SizedBox(
                    width: double.infinity,
                    height: 48,
                    child: OutlinedButton.icon(
                      onPressed: () {
                        final wid = int.parse(branch['workshop'].toString());
                        Navigator.pop(sheetContext);
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (_) => WorkshopReviewsScreen(
                              workshopId: wid,
                              workshopName:
                                  branch['workshop_name']?.toString() ??
                                  'Workshop',
                              isPublic: true,
                              canLeaveReview: true,
                            ),
                          ),
                        );
                      },
                      icon: const Icon(
                        Icons.star_rate_rounded,
                        color: Colors.amber,
                      ),
                      label: Text(
                        branch['average_rating'] != null
                            ? 'View Reviews (${branch['average_rating']} ★ • ${branch['review_count'] ?? 0})'
                            : 'View Reviews & Ratings',
                      ),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: workshopNavy,
                        side: const BorderSide(color: Color(0xFFD8DEE8)),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _detailRow(IconData icon, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          Icon(icon, color: workshopBlue, size: 21),
          const SizedBox(width: 10),
          Expanded(
            child: Text(value, style: const TextStyle(color: Colors.blueGrey)),
          ),
        ],
      ),
    );
  }

  Widget _workshopIcon() {
    return Container(
      height: 56,
      width: 56,
      decoration: BoxDecoration(
        color: const Color(0xFFEAF3FF),
        borderRadius: BorderRadius.circular(16),
      ),
      child: const Icon(Icons.car_repair, color: workshopBlue, size: 30),
    );
  }

  Widget _buildCityFilterChips() {
    final cities = _cities;
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: cities.map((city) {
          final selected = _selectedCity == city;

          return Padding(
            padding: const EdgeInsets.only(right: 9),
            child: ChoiceChip(
              label: Text(city),
              selected: selected,
              onSelected: (_) {
                setState(() => _selectedCity = city);
              },
              selectedColor: workshopBlue,
              backgroundColor: Colors.white,
              labelStyle: TextStyle(
                color: selected ? Colors.white : workshopNavy,
                fontWeight: FontWeight.w600,
              ),
              side: BorderSide(
                color: selected ? workshopBlue : const Color(0xFFE0E6EF),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildWorkshopCard(Map<String, dynamic> branch) {
    final services = _extractServiceNames(branch);
    final isPrimary = branch['is_primary'] == true;

    return Card(
      elevation: 0,
      color: Colors.white,
      margin: const EdgeInsets.only(bottom: 15),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(17),
        side: const BorderSide(color: Color(0xFFE3EAF3)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(17),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                _workshopIcon(),
                const SizedBox(width: 13),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        _branchTitle(branch),
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                          color: workshopNavy,
                        ),
                      ),
                      const SizedBox(height: 5),
                      Text(
                        _branchLocation(branch),
                        style: const TextStyle(
                          color: Colors.blueGrey,
                          fontSize: 13,
                        ),
                      ),
                    ],
                  ),
                ),
                if (isPrimary)
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 5,
                    ),
                    decoration: BoxDecoration(
                      color: const Color(0xFFE8F5E9),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: const Text(
                      'Main Branch',
                      style: TextStyle(
                        color: Colors.green,
                        fontSize: 11,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
              ],
            ),
            if (services.isNotEmpty) ...[
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: services.take(4).map((service) {
                  return Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 5,
                    ),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF1F5FB),
                      borderRadius: BorderRadius.circular(18),
                    ),
                    child: Text(
                      service,
                      style: const TextStyle(
                        color: workshopNavy,
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  );
                }).toList(),
              ),
            ],
            const SizedBox(height: 14),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  _startingPriceLabel(branch),
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    color: workshopBlue,
                    fontSize: 15,
                  ),
                ),
                ElevatedButton(
                  onPressed: () => _showWorkshopDetails(branch),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: workshopBlue,
                    foregroundColor: Colors.white,
                    elevation: 0,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(11),
                    ),
                  ),
                  child: const Text('View Details'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final workshops = _filteredBranches;

    return Scaffold(
      backgroundColor: workshopBackground,
      appBar: AppBar(
        backgroundColor: Colors.white,
        elevation: 0,
        iconTheme: const IconThemeData(color: workshopNavy),
        title: const Text(
          'Find Workshops',
          style: TextStyle(color: workshopNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            icon: const Icon(Icons.refresh_rounded, color: workshopNavy),
            onPressed: _loadBranches,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadBranches,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              TextField(
                controller: _searchController,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(
                  hintText: 'Search workshop, branch, city, or service...',
                  prefixIcon: const Icon(Icons.search, color: workshopBlue),
                  suffixIcon: _searchController.text.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear),
                          onPressed: () {
                            _searchController.clear();
                            setState(() {});
                          },
                        )
                      : null,
                  filled: true,
                  fillColor: Colors.white,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14),
                    borderSide: const BorderSide(color: Color(0xFFE3EAF3)),
                  ),
                  enabledBorder: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14),
                    borderSide: const BorderSide(color: Color(0xFFE3EAF3)),
                  ),
                ),
              ),
              const SizedBox(height: 14),
              if (_cities.length > 1) ...[
                _buildCityFilterChips(),
                const SizedBox(height: 14),
              ],
              Expanded(
                child: _isLoading
                    ? const Center(child: CircularProgressIndicator())
                    : _error != null
                    ? Center(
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
                              onPressed: _loadBranches,
                              child: const Text('Retry'),
                            ),
                          ],
                        ),
                      )
                    : workshops.isEmpty
                    ? ListView(
                        children: const [
                          SizedBox(height: 80),
                          Icon(
                            Icons.store_mall_directory_outlined,
                            size: 64,
                            color: Colors.blueGrey,
                          ),
                          SizedBox(height: 14),
                          Text(
                            'No matching workshops found.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                              color: workshopNavy,
                            ),
                          ),
                          SizedBox(height: 6),
                          Text(
                            'Try clearing your search or selecting another city.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: Colors.blueGrey),
                          ),
                        ],
                      )
                    : ListView.builder(
                        itemCount: workshops.length,
                        itemBuilder: (context, index) =>
                            _buildWorkshopCard(workshops[index]),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
