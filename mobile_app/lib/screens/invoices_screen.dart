import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../services/billing_service.dart';
import '../services/repair_service.dart';

const Color _invoiceBlue = Color(0xFF1565C0);
const Color _invoiceNavy = Color(0xFF102A43);
const Color _invoiceBg = Color(0xFFF5F7FB);

class InvoicesScreen extends StatefulWidget {
  const InvoicesScreen({
    super.key,
    this.branchId,
    this.canManage = false,
    this.initialInvoices,
  });

  final int? branchId;
  final bool canManage;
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

  void _showMessage(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _openCreateInvoiceDialog() async {
    List<Map<String, dynamic>> repairJobs = [];
    if (widget.initialInvoices == null) {
      try {
        repairJobs = await RepairService.getRepairJobs(
          branchId: widget.branchId,
        );
      } catch (_) {
        repairJobs = [];
      }
    }
    if (!mounted) return;

    final created = await showDialog<bool>(
      context: context,
      builder: (dialogContext) =>
          _CreateInvoiceDialog(repairJobs: repairJobs, onError: _showMessage),
    );

    if (created == true && mounted) {
      _showMessage('Invoice created successfully.');
      await _loadInvoices();
    }
  }

  Future<void> _openRecordPaymentDialog(
    int invoiceId,
    Map<String, dynamic> invoice,
  ) async {
    final recorded = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => _RecordPaymentDialog(
        invoiceId: invoiceId,
        initialAmount: invoice['balance_due']?.toString() ?? '',
        isPreviewMode: widget.initialInvoices != null,
        onPreviewRecorded: () {
          invoice['status'] = 'PAID';
          invoice['balance_due'] = '0.00';
        },
        onError: _showMessage,
      ),
    );

    if (recorded == true && mounted) {
      if (widget.initialInvoices != null) {
        setState(() {});
      } else {
        await _loadInvoices();
      }
      _showMessage('Cash payment recorded.');
    }
  }

  Future<void> _uploadBillImageForInvoice(int invoiceId) async {
    final picked = await FilePicker.pickFiles(type: FileType.image);
    if (picked.isEmpty) return;
    final file = picked.first;
    final bytes = await file.xFile.readAsBytes();

    try {
      await BillingService.uploadInvoiceBillImage(
        invoiceId,
        bytes: bytes,
        fileName: file.name,
      );
      _showMessage('Bill photo uploaded.');
      await _loadInvoices();
    } catch (error) {
      _showMessage('Upload failed: $error');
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
                  if (invoiceId != null && widget.canManage) ...[
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 10,
                      runSpacing: 8,
                      children: [
                        if ((invoice['status']?.toString().toUpperCase() ??
                                '') !=
                            'PAID')
                          ElevatedButton.icon(
                            onPressed: () {
                              Navigator.pop(sheetContext);
                              _openRecordPaymentDialog(invoiceId, invoice);
                            },
                            style: ElevatedButton.styleFrom(
                              backgroundColor: Colors.green,
                              foregroundColor: Colors.white,
                            ),
                            icon: const Icon(Icons.payments_outlined, size: 18),
                            label: const Text('Record Cash Payment'),
                          ),
                        OutlinedButton.icon(
                          onPressed: () {
                            Navigator.pop(sheetContext);
                            _uploadBillImageForInvoice(invoiceId);
                          },
                          icon: const Icon(
                            Icons.add_a_photo_outlined,
                            size: 18,
                          ),
                          label: const Text('Upload Bill Photo'),
                        ),
                      ],
                    ),
                  ],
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
      floatingActionButton: widget.canManage
          ? FloatingActionButton.extended(
              onPressed: _openCreateInvoiceDialog,
              backgroundColor: _invoiceBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.receipt_long_rounded),
              label: const Text('Create Invoice'),
            )
          : null,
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

class _RecordPaymentDialog extends StatefulWidget {
  const _RecordPaymentDialog({
    required this.invoiceId,
    required this.initialAmount,
    required this.isPreviewMode,
    required this.onPreviewRecorded,
    required this.onError,
  });

  final int invoiceId;
  final String initialAmount;
  final bool isPreviewMode;
  final VoidCallback onPreviewRecorded;
  final ValueChanged<String> onError;

  @override
  State<_RecordPaymentDialog> createState() => _RecordPaymentDialogState();
}

class _RecordPaymentDialogState extends State<_RecordPaymentDialog> {
  late final TextEditingController _amountController;
  final _refController = TextEditingController();
  final _notesController = TextEditingController();
  final _formKey = GlobalKey<FormState>();
  bool _isSaving = false;

  @override
  void initState() {
    super.initState();
    _amountController = TextEditingController(text: widget.initialAmount);
  }

  @override
  void dispose() {
    _amountController.dispose();
    _refController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate() || _isSaving) return;
    final amount = num.parse(_amountController.text.trim());
    if (widget.isPreviewMode) {
      widget.onPreviewRecorded();
      Navigator.pop(context, true);
      return;
    }

    setState(() => _isSaving = true);
    try {
      await BillingService.recordCashPayment(
        widget.invoiceId,
        amount: amount,
        referenceNumber: _refController.text.trim(),
        notes: _notesController.text.trim(),
      );
      if (mounted) Navigator.pop(context, true);
    } catch (error) {
      if (mounted) setState(() => _isSaving = false);
      widget.onError('Payment failed: $error');
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Record Cash Payment'),
      content: Form(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextFormField(
              controller: _amountController,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: const InputDecoration(labelText: 'Amount (Rs.) *'),
              validator: (v) {
                final n = num.tryParse(v?.trim() ?? '');
                return (n == null || n <= 0) ? 'Must be > 0' : null;
              },
            ),
            TextFormField(
              controller: _refController,
              decoration: const InputDecoration(
                labelText: 'Reference Number (optional)',
              ),
            ),
            TextFormField(
              controller: _notesController,
              decoration: const InputDecoration(labelText: 'Notes (optional)'),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSaving ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSaving ? null : _submit,
          child: Text(_isSaving ? 'Recording...' : 'Record Payment'),
        ),
      ],
    );
  }
}

class _InvoiceLineItemDraft {
  _InvoiceLineItemDraft();

  String itemType = 'LABOR';
  final TextEditingController descriptionController = TextEditingController();
  final TextEditingController quantityController = TextEditingController(
    text: '1',
  );
  final TextEditingController unitPriceController = TextEditingController();

  void dispose() {
    descriptionController.dispose();
    quantityController.dispose();
    unitPriceController.dispose();
  }
}

class _CreateInvoiceDialog extends StatefulWidget {
  const _CreateInvoiceDialog({required this.repairJobs, required this.onError});

  final List<Map<String, dynamic>> repairJobs;
  final void Function(String message) onError;

  @override
  State<_CreateInvoiceDialog> createState() => _CreateInvoiceDialogState();
}

class _CreateInvoiceDialogState extends State<_CreateInvoiceDialog> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _repairIdController;
  final _discountController = TextEditingController(text: '0');
  final _taxController = TextEditingController(text: '0');
  final _notesController = TextEditingController();
  final List<_InvoiceLineItemDraft> _lineItems = [_InvoiceLineItemDraft()];

  int? _selectedRepairId;
  List<int>? _billImageBytes;
  String? _billImageName;
  bool _isSubmitting = false;

  @override
  void initState() {
    super.initState();
    if (widget.repairJobs.isNotEmpty) {
      _selectedRepairId = int.tryParse(
        widget.repairJobs.first['id']?.toString() ?? '',
      );
    }
    _repairIdController = TextEditingController(
      text: _selectedRepairId?.toString() ?? '',
    );
  }

  @override
  void dispose() {
    _repairIdController.dispose();
    _discountController.dispose();
    _taxController.dispose();
    _notesController.dispose();
    for (final item in _lineItems) {
      item.dispose();
    }
    super.dispose();
  }

  void _addLineItem() {
    setState(() => _lineItems.add(_InvoiceLineItemDraft()));
  }

  void _removeLineItem(int index) {
    if (_lineItems.length <= 1) return;
    setState(() {
      final removed = _lineItems.removeAt(index);
      removed.dispose();
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    final repairId =
        _selectedRepairId ?? int.tryParse(_repairIdController.text.trim());
    if (repairId == null) return;

    setState(() => _isSubmitting = true);
    try {
      final itemsPayload = _lineItems
          .map(
            (item) => {
              'item_type': item.itemType,
              'description': item.descriptionController.text.trim(),
              'quantity': int.parse(item.quantityController.text.trim()),
              'unit_price': num.parse(item.unitPriceController.text.trim()),
            },
          )
          .toList();

      final invoice = await BillingService.createInvoice(
        repairJobId: repairId,
        items: itemsPayload,
        discount: num.tryParse(_discountController.text.trim()) ?? 0,
        tax: num.tryParse(_taxController.text.trim()) ?? 0,
        notes: _notesController.text.trim(),
      );

      final newId = int.tryParse(invoice['id']?.toString() ?? '');
      if (newId != null && _billImageBytes != null && _billImageName != null) {
        await BillingService.uploadInvoiceBillImage(
          newId,
          bytes: _billImageBytes!,
          fileName: _billImageName!,
        );
      }

      if (mounted) {
        Navigator.pop(context, true);
      }
    } catch (error) {
      if (mounted) {
        setState(() => _isSubmitting = false);
      }
      widget.onError('Could not create invoice: $error');
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Create Invoice'),
      content: Form(
        key: _formKey,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (widget.repairJobs.isNotEmpty)
                DropdownButtonFormField<int>(
                  initialValue: _selectedRepairId,
                  isExpanded: true,
                  decoration: const InputDecoration(labelText: 'Repair Job *'),
                  items: widget.repairJobs.map((job) {
                    final id = int.tryParse(job['id'].toString());
                    final label =
                        '#${job['id']} — ${job['vehicle_name'] ?? 'Vehicle'} (${job['status'] ?? ''})';
                    return DropdownMenuItem<int>(
                      value: id,
                      child: Text(label, overflow: TextOverflow.ellipsis),
                    );
                  }).toList(),
                  onChanged: (v) {
                    setState(() {
                      _selectedRepairId = v;
                      _repairIdController.text = v?.toString() ?? '';
                    });
                  },
                  validator: (v) => v == null ? 'Select a repair job' : null,
                )
              else
                TextFormField(
                  controller: _repairIdController,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Repair Job ID *',
                  ),
                  validator: (v) => int.tryParse(v?.trim() ?? '') == null
                      ? 'Enter valid repair ID'
                      : null,
                ),
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Line Items',
                    style: TextStyle(fontWeight: FontWeight.bold),
                  ),
                  TextButton.icon(
                    onPressed: _isSubmitting ? null : _addLineItem,
                    icon: const Icon(Icons.add, size: 18),
                    label: const Text('Add Item'),
                  ),
                ],
              ),
              ...List.generate(_lineItems.length, (index) {
                final draft = _lineItems[index];
                return Container(
                  margin: const EdgeInsets.only(bottom: 10),
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF5F7FB),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(
                            'Item #${index + 1}',
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                          const Spacer(),
                          if (_lineItems.length > 1)
                            IconButton(
                              tooltip: 'Remove item',
                              icon: const Icon(
                                Icons.delete_outline,
                                size: 18,
                                color: Colors.red,
                              ),
                              onPressed: _isSubmitting
                                  ? null
                                  : () => _removeLineItem(index),
                            ),
                        ],
                      ),
                      DropdownButtonFormField<String>(
                        initialValue: draft.itemType,
                        decoration: const InputDecoration(
                          labelText: 'Item Type',
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'LABOR',
                            child: Text('Labor'),
                          ),
                          DropdownMenuItem(
                            value: 'PART',
                            child: Text('Spare Part'),
                          ),
                          DropdownMenuItem(
                            value: 'OTHER',
                            child: Text('Other'),
                          ),
                        ],
                        onChanged: (v) {
                          if (v != null) setState(() => draft.itemType = v);
                        },
                      ),
                      TextFormField(
                        controller: draft.descriptionController,
                        decoration: const InputDecoration(
                          labelText: 'Description *',
                        ),
                        validator: (v) =>
                            v == null || v.trim().isEmpty ? 'Required' : null,
                      ),
                      Row(
                        children: [
                          Expanded(
                            child: TextFormField(
                              controller: draft.quantityController,
                              keyboardType: TextInputType.number,
                              decoration: const InputDecoration(
                                labelText: 'Qty *',
                              ),
                              validator: (v) {
                                final n = int.tryParse(v?.trim() ?? '');
                                return (n == null || n <= 0) ? '> 0' : null;
                              },
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            flex: 2,
                            child: TextFormField(
                              controller: draft.unitPriceController,
                              keyboardType:
                                  const TextInputType.numberWithOptions(
                                    decimal: true,
                                  ),
                              decoration: const InputDecoration(
                                labelText: 'Unit Price (Rs.) *',
                              ),
                              validator: (v) {
                                final n = num.tryParse(v?.trim() ?? '');
                                return (n == null || n <= 0) ? '> 0' : null;
                              },
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                );
              }),
              TextFormField(
                controller: _discountController,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(labelText: 'Discount (Rs.)'),
              ),
              TextFormField(
                controller: _taxController,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(labelText: 'Tax (Rs.)'),
              ),
              TextFormField(
                controller: _notesController,
                decoration: const InputDecoration(
                  labelText: 'Notes (optional)',
                ),
              ),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: _isSubmitting
                    ? null
                    : () async {
                        final picked = await FilePicker.pickFiles(
                          type: FileType.image,
                        );
                        if (picked.isNotEmpty) {
                          final file = picked.first;
                          final bytes = await file.xFile.readAsBytes();
                          setState(() {
                            _billImageBytes = bytes;
                            _billImageName = file.name;
                          });
                        }
                      },
                icon: const Icon(Icons.photo_camera_outlined),
                label: Text(
                  _billImageName == null
                      ? 'Attach Bill Photo (optional)'
                      : 'Photo: $_billImageName',
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.pop(context, false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          child: Text(_isSubmitting ? 'Creating...' : 'Create'),
        ),
      ],
    );
  }
}
