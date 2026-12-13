import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../services/billing_service.dart';

const Color _invoiceBlue = Color(0xFF1565C0);
const Color _invoiceNavy = Color(0xFF102A43);
const Color _invoiceBg = Color(0xFFF5F7FB);

class InvoicesScreen extends StatefulWidget {
  const InvoicesScreen({super.key, this.branchId, this.initialInvoices});

  final int? branchId;
  final List<Map<String, dynamic>>? initialInvoices;

  @override
  State<InvoicesScreen> createState() => _InvoicesScreenState();
}

class _InvoicesScreenState extends State<InvoicesScreen> {
  List<Map<String, dynamic>> _invoices = [];
  String _selectedStatus = 'ALL';
  bool _isLoading = true;
  String? _error;

  static const List<String> _statuses = [
    'ALL',
    'UNPAID',
    'PARTIALLY_PAID',
    'PAID',
  ];

  @override
  void initState() {
    super.initState();
    if (widget.initialInvoices != null) {
      _invoices = List<Map<String, dynamic>>.from(widget.initialInvoices!);
      _isLoading = false;
    } else {
      _loadInvoices();
    }
  }

  Future<void> _loadInvoices() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final invoices = await BillingService.getInvoices(
        branchId: widget.branchId,
      );
      if (!mounted) return;
      setState(() {
        _invoices = invoices;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _error = 'Unable to load invoices: $error';
      });
    }
  }

  List<Map<String, dynamic>> get _filteredInvoices {
    if (_selectedStatus == 'ALL') return _invoices;
    return _invoices
        .where(
          (inv) =>
              (inv['status']?.toString().toUpperCase() ?? '') ==
              _selectedStatus,
        )
        .toList();
  }

  String _statusLabel(String status) {
    switch (status.toUpperCase()) {
      case 'ALL':
        return 'All';
      case 'UNPAID':
        return 'Unpaid';
      case 'PARTIALLY_PAID':
        return 'Partially Paid';
      case 'PAID':
        return 'Paid';
      case 'CANCELLED':
        return 'Cancelled';
      default:
        return status;
    }
  }

  Color _statusColor(String status) {
    switch (status.toUpperCase()) {
      case 'PAID':
        return Colors.green;
      case 'PARTIALLY_PAID':
        return Colors.orange;
      case 'UNPAID':
        return Colors.redAccent;
      default:
        return Colors.blueGrey;
    }
  }

  void _showBillImageDialog(int invoiceId, String invoiceNumber) {
    showDialog<void>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: Text('Receipt — $invoiceNumber'),
          content: SizedBox(
            width: 340,
            child: FutureBuilder<Uint8List>(
              future: BillingService.getInvoiceBillImageBytes(invoiceId),
              builder: (context, snapshot) {
                if (snapshot.connectionState == ConnectionState.waiting) {
                  return const SizedBox(
                    height: 160,
                    child: Center(child: CircularProgressIndicator()),
                  );
                }
                if (snapshot.hasError || !snapshot.hasData) {
                  return Text(
                    'Unable to load receipt image: ${snapshot.error ?? 'Not found'}',
                    style: const TextStyle(color: Colors.red),
                  );
                }
                return SingleChildScrollView(
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(12),
                    child: Image.memory(snapshot.data!, fit: BoxFit.contain),
                  ),
                );
              },
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Close'),
            ),
          ],
        );
      },
    );
  }

  void _showInvoiceDetails(Map<String, dynamic> invoice) {
    final invoiceId = int.tryParse(invoice['id']?.toString() ?? '');
    final items = invoice['items'] is List
        ? (invoice['items'] as List)
              .map((item) => Map<String, dynamic>.from(item as Map))
              .toList()
        : <Map<String, dynamic>>[];

    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      backgroundColor: Colors.white,
      builder: (sheetContext) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    invoice['invoice_number']?.toString() ?? 'Invoice',
                    style: const TextStyle(
                      fontSize: 19,
                      fontWeight: FontWeight.bold,
                      color: _invoiceNavy,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Branch: ${invoice['branch_name'] ?? 'Workshop'}',
                    style: const TextStyle(color: Colors.blueGrey),
                  ),
                  if ((invoice['issue_date']?.toString() ?? '').isNotEmpty)
                    Text(
                      'Issued: ${invoice['issue_date']}',
                      style: const TextStyle(color: Colors.blueGrey),
                    ),
                  const SizedBox(height: 16),
                  const Text(
                    'Line Items',
                    style: TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 15,
                      color: _invoiceNavy,
                    ),
                  ),
                  const SizedBox(height: 8),
                  if (items.isEmpty)
                    const Text(
                      'No line items listed.',
                      style: TextStyle(color: Colors.blueGrey),
                    )
                  else
                    ...items.map((item) {
                      final desc = item['description']?.toString() ?? 'Item';
                      final qty = item['quantity']?.toString() ?? '1';
                      final lineTotal =
                          item['line_total']?.toString() ??
                          item['unit_price']?.toString() ??
                          '0';
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Text(
                                '$desc (x$qty)',
                                style: const TextStyle(color: _invoiceNavy),
                              ),
                            ),
                            Text(
                              'Rs. $lineTotal',
                              style: const TextStyle(
                                fontWeight: FontWeight.w600,
                                color: _invoiceNavy,
                              ),
                            ),
                          ],
                        ),
                      );
                    }),
                  const Divider(height: 24),
                  _summaryRow('Subtotal', 'Rs. ${invoice['subtotal'] ?? '0'}'),
                  _summaryRow('Discount', 'Rs. ${invoice['discount'] ?? '0'}'),
                  _summaryRow('Tax', 'Rs. ${invoice['tax'] ?? '0'}'),
                  _summaryRow(
                    'Total',
                    'Rs. ${invoice['total_amount'] ?? '0'}',
                    bold: true,
                  ),
                  _summaryRow('Paid', 'Rs. ${invoice['amount_paid'] ?? '0'}'),
                  _summaryRow(
                    'Balance Due',
                    'Rs. ${invoice['balance_due'] ?? '0'}',
                    bold: true,
                    color: _invoiceBlue,
                  ),
                  if (invoiceId != null &&
                      (invoice['bill_image']?.toString().isNotEmpty ??
                          false)) ...[
                    const SizedBox(height: 12),
                    SizedBox(
                      width: double.infinity,
                      child: OutlinedButton.icon(
                        onPressed: () => _showBillImageDialog(
                          invoiceId,
                          invoice['invoice_number']?.toString() ?? 'Invoice',
                        ),
                        icon: const Icon(Icons.image_outlined),
                        label: const Text('View Bill Image'),
                      ),
                    ),
                  ],
                  if (invoiceId != null && widget.initialInvoices == null) ...[
                    const SizedBox(height: 14),
                    FutureBuilder<List<Map<String, dynamic>>>(
                      future: BillingService.getInvoicePayments(invoiceId),
                      builder: (context, snapshot) {
                        if (snapshot.connectionState ==
                            ConnectionState.waiting) {
                          return const LinearProgressIndicator();
                        }
                        final payments = snapshot.data ?? const [];
                        if (payments.isEmpty) {
                          return const Text(
                            'No payments recorded yet.',
                            style: TextStyle(
                              color: Colors.blueGrey,
                              fontSize: 13,
                            ),
                          );
                        }
                        return Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'Payment History',
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                color: _invoiceNavy,
                              ),
                            ),
                            const SizedBox(height: 6),
                            ...payments.map((payment) {
                              final amount =
                                  payment['amount']?.toString() ?? '0';
                              final method =
                                  payment['method']?.toString() ?? 'CASH';
                              final ref =
                                  payment['reference_number']?.toString() ?? '';
                              return ListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                leading: const Icon(
                                  Icons.payments_outlined,
                                  color: Colors.green,
                                ),
                                title: Text('Rs. $amount ($method)'),
                                subtitle: ref.isNotEmpty
                                    ? Text('Ref: $ref')
                                    : null,
                              );
                            }),
                          ],
                        );
                      },
                    ),
                  ],
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _summaryRow(
    String label,
    String value, {
    bool bold = false,
    Color? color,
  }) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: TextStyle(
              color: Colors.blueGrey,
              fontWeight: bold ? FontWeight.bold : FontWeight.normal,
            ),
          ),
          Text(
            value,
            style: TextStyle(
              color: color ?? _invoiceNavy,
              fontWeight: bold ? FontWeight.bold : FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInvoiceCard(Map<String, dynamic> invoice) {
    final number = invoice['invoice_number']?.toString() ?? 'Invoice';
    final branch = invoice['branch_name']?.toString() ?? 'Workshop';
    final status = invoice['status']?.toString() ?? 'UNPAID';
    final total = invoice['total_amount']?.toString() ?? '0';
    final balance = invoice['balance_due']?.toString() ?? '0';
    final color = _statusColor(status);

    return Card(
      color: Colors.white,
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 14),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE3EAF3)),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () => _showInvoiceDetails(invoice),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    child: Text(
                      number,
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.bold,
                        color: _invoiceNavy,
                      ),
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: color.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(16),
                    ),
                    child: Text(
                      _statusLabel(status),
                      style: TextStyle(
                        color: color,
                        fontSize: 12,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(branch, style: const TextStyle(color: Colors.blueGrey)),
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    'Total: Rs. $total',
                    style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      color: _invoiceNavy,
                    ),
                  ),
                  Text(
                    'Balance: Rs. $balance',
                    style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      color: _invoiceBlue,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final invoices = _filteredInvoices;

    return Scaffold(
      backgroundColor: _invoiceBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: _invoiceNavy,
        elevation: 0,
        title: const Text(
          'Invoices & Billing',
          style: TextStyle(color: _invoiceNavy, fontWeight: FontWeight.bold),
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh invoices',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadInvoices,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadInvoices,
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: _statuses.map((status) {
                    final selected = _selectedStatus == status;
                    return Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: ChoiceChip(
                        label: Text(_statusLabel(status)),
                        selected: selected,
                        onSelected: (_) =>
                            setState(() => _selectedStatus = status),
                        selectedColor: _invoiceBlue,
                        backgroundColor: Colors.white,
                        labelStyle: TextStyle(
                          color: selected ? Colors.white : _invoiceNavy,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 16),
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
                              onPressed: _loadInvoices,
                              child: const Text('Retry'),
                            ),
                          ],
                        ),
                      )
                    : invoices.isEmpty
                    ? ListView(
                        children: const [
                          SizedBox(height: 80),
                          Icon(
                            Icons.receipt_long_outlined,
                            size: 64,
                            color: Colors.blueGrey,
                          ),
                          SizedBox(height: 12),
                          Text(
                            'No invoices found.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                              color: _invoiceNavy,
                            ),
                          ),
                          SizedBox(height: 6),
                          Text(
                            'Repair invoices issued by workshops will appear here.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: Colors.blueGrey),
                          ),
                        ],
                      )
                    : ListView.builder(
                        itemCount: invoices.length,
                        itemBuilder: (context, index) =>
                            _buildInvoiceCard(invoices[index]),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
