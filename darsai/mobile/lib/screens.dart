import 'dart:convert';
import 'dart:io';
import 'package:crypto/crypto.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:pdfx/pdfx.dart';
import 'package:http/http.dart' as http;
import 'api.dart';
import 'download_request.dart';
import 'models.dart';
import 'providers.dart';
import 'widgets.dart';

void openBook(BuildContext context, Book book) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => BookScreen(book: book)));

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});
  @override ConsumerState<HomeScreen> createState() => _HomeState();
}

class _HomeState extends ConsumerState<HomeScreen> {
  int page = 0;
  String query = '';
  @override void initState() {
    super.initState();
    ref.read(storeProvider).setting('dark').then((value) { if (mounted) { ref.read(darkProvider.notifier).state = value == 'true'; } }).catchError((_) {});
  }
  @override Widget build(BuildContext context) {
    final books = ref.watch(booksProvider);
    return Scaffold(
      appBar: AppBar(title: const Row(children: [BrandMark(size: 36), SizedBox(width: 10), Text('DarsAI', style: TextStyle(fontWeight: FontWeight.w800, letterSpacing: -.5))]),
        actions: [IconButton(tooltip: 'تنظیمات و حساب', onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => const SettingsScreen())), icon: const Icon(Icons.person_outline_rounded)), const SizedBox(width: 8)]),
      body: SafeArea(child: switch (page) {
        0 => books.when(loading: () => const Center(child: CircularProgressIndicator()), error: (e, _) => EmptyState(icon: Icons.cloud_off, title: 'فهرست بار نشد', description: '$e', action: TextButton(onPressed: () => ref.invalidate(booksProvider), child: const Text('کوشش دوباره'))),
          data: (items) => RefreshIndicator(onRefresh: () async { ref.invalidate(booksProvider); await ref.read(booksProvider.future); }, child: CustomScrollView(slivers: [
            SliverToBoxAdapter(child: Padding(padding: const EdgeInsets.fromLTRB(22, 14, 22, 20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('سلام، آینده‌ساز!', style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800)),
              const SizedBox(height: 6), Text('امروز یک قدم پیش‌تر برو.', style: TextStyle(color: Theme.of(context).hintColor, fontSize: 16)), const SizedBox(height: 24),
              Container(width: double.infinity, padding: const EdgeInsets.all(25), decoration: BoxDecoration(gradient: const LinearGradient(colors: [Color(0xFF4F46E5), Color(0xFF3730A3)], begin: Alignment.topRight, end: Alignment.bottomLeft), borderRadius: BorderRadius.circular(28)),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  const Row(children: [Icon(Icons.auto_awesome, color: Color(0xFF6EE7B7)), SizedBox(width: 8), Text('همراه هوشمند یادگیری', style: TextStyle(color: Colors.white70))]), const SizedBox(height: 20),
                  const Text('هر درس، یک قدم\nبه سوی آینده', style: TextStyle(color: Colors.white, fontSize: 28, fontWeight: FontWeight.bold, height: 1.6)), const SizedBox(height: 20),
                  FilledButton.icon(style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: const Color(0xFF4338CA)), onPressed: () => _chooseTutor(items), icon: const Icon(Icons.arrow_back_rounded), label: const Text('آغاز یادگیری')),
                ])), const SizedBox(height: 24),
              Row(children: [const Expanded(child: Text('مضمون‌های صنف دوازدهم', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold))), Text('${items.length} مضمون', style: TextStyle(color: Theme.of(context).hintColor, fontSize: 12))]),
              const SizedBox(height: 10), const Text('دسترسی به محتوا پس از اجازه نشر و تأیید کتاب فعال می‌شود.', style: TextStyle(fontSize: 12, height: 1.8)),
            ]))),
            SliverPadding(padding: const EdgeInsets.fromLTRB(22, 0, 22, 24), sliver: SliverLayoutBuilder(builder: (context, constraints) => SliverGrid(delegate: SliverChildBuilderDelegate((context, i) => BookCard(book: items[i], onTap: () => openBook(context, items[i])), childCount: items.length), gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: constraints.crossAxisExtent > 700 ? 4 : 2, mainAxisSpacing: 14, crossAxisSpacing: 14, mainAxisExtent: 195)))),
            const SliverToBoxAdapter(child: Padding(padding: EdgeInsets.only(bottom: 24), child: Text('ساخته‌شده با امید، برای افغانستان\nRadman Labs', textAlign: TextAlign.center, style: TextStyle(fontSize: 11, color: Colors.grey, height: 1.8)))),
          ]))),
        1 => Column(children: [Padding(padding: const EdgeInsets.all(20), child: TextField(onChanged: (v) => setState(() => query = v), decoration: const InputDecoration(hintText: 'جستجوی نام کتاب…', prefixIcon: Icon(Icons.search_rounded)))),
          Expanded(child: books.when(loading: () => const Center(child: CircularProgressIndicator()), error: (e, _) => Text('$e'), data: (items) {
            final filtered = items.where((b) => normalizeDari(b.title).contains(normalizeDari(query)) || b.id.contains(query.toLowerCase())).toList();
            return ListView.separated(padding: const EdgeInsets.symmetric(horizontal: 20), itemCount: filtered.length, separatorBuilder: (context, index) => const SizedBox(height: 10), itemBuilder: (context, i) {
              final b = filtered[i]; final (icon, color) = subjectStyle(b.id);
              return Card(child: ListTile(contentPadding: const EdgeInsets.all(12), leading: Icon(icon, color: color, size: 32), title: Text(b.title), subtitle: Text(b.ready ? 'صنف دوازدهم · کتاب تأییدشده' : 'منبع رسمی · اجازه استفاده در انتظار'), trailing: const Icon(Icons.chevron_left), onTap: () => openBook(context, b)));
            });
          }))]),
        2 => const HistoryScreen(),
        _ => const ProgressScreen(),
      }),
      bottomNavigationBar: NavigationBar(selectedIndex: page, onDestinationSelected: (i) => setState(() => page = i), destinations: const [
        NavigationDestination(icon: Icon(Icons.space_dashboard_outlined), selectedIcon: Icon(Icons.space_dashboard_rounded), label: 'خانه'),
        NavigationDestination(icon: Icon(Icons.local_library_outlined), selectedIcon: Icon(Icons.local_library_rounded), label: 'کتابخانه'),
        NavigationDestination(icon: Icon(Icons.chat_bubble_outline_rounded), selectedIcon: Icon(Icons.chat_bubble_rounded), label: 'گفتگوها'),
        NavigationDestination(icon: Icon(Icons.insights_rounded), label: 'پیشرفت'),
      ]),
    );
  }
  Future<void> _chooseTutor(List<Book> books) async {
    final book = await showModalBottomSheet<Book>(context: context, showDragHandle: true, builder: (context) => ListView(children: [const ListTile(title: Text('مضمون خود را انتخاب کنید', style: TextStyle(fontWeight: FontWeight.bold))), for (final b in books) ListTile(title: Text(b.title), trailing: Icon(b.ready ? Icons.arrow_back : Icons.lock_outline), onTap: () => Navigator.pop(context, b))]));
    if (book != null && mounted) { openBook(context, book); }
  }
}

class BookScreen extends ConsumerStatefulWidget {
  final Book book;
  const BookScreen({super.key, required this.book});
  @override ConsumerState<BookScreen> createState() => _BookState();
}

class _BookState extends ConsumerState<BookScreen> {
  List<dynamic>? chapters;
  String? error;
  bool downloading = false;
  @override void initState() { super.initState(); if (widget.book.ready) { _load(); } }
  Future<void> _load() async {
    setState(() => error = null);
    try { final data = await ref.read(apiProvider).request('/v1/books/${widget.book.id}/chapters'); if (mounted) { setState(() => chapters = data['chapters'] as List); } }
    catch (e) { if (mounted) { setState(() => error = '$e'); } }
  }
  Future<void> _read({int? page}) async {
    if (downloading) { return; }
    setState(() => downloading = true);
    try {
      final store = ref.read(storeProvider);
      var row = await store.downloaded(widget.book.id);
      if (row == null || !await File(row['path'] as String).exists()) {
        if (!widget.book.distributable || widget.book.sha256 == null) { throw const ApiError('اجازه دریافت آفلاین این کتاب موجود نیست.'); }
        final api = ref.read(apiProvider);
        final request = await api.client.send((await _pdfRequest(api))).timeout(const Duration(seconds: 25));
        if (request.statusCode != 200) { throw const ApiError('کتاب دریافت نشد؛ حساب و اجازه نشر را بررسی کنید.'); }
        final directory = await getApplicationDocumentsDirectory();
        final path = '${directory.path}/${widget.book.id}.pdf';
        final file = File('$path.part');
        final sink = file.openWrite();
        var bytes = 0;
        try {
          await for (final block in request.stream.timeout(const Duration(seconds: 30))) {
            bytes += block.length;
            if (bytes > 150000000) { throw const ApiError('حجم کتاب بیش از حد مجاز است.'); }
            sink.add(block);
          }
          await sink.flush();
        } finally { await sink.close(); }
        final digest = await sha256.bind(file.openRead()).first;
        if (digest.toString() != widget.book.sha256) { await file.delete(); throw const ApiError('فایل کتاب ناقص است؛ دوباره کوشش کنید.'); }
        await file.rename(path);
        await store.download(widget.book.id, path);
        row = await store.downloaded(widget.book.id);
      }
      final downloaded = row!;
      if (mounted) { await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => ReaderScreen(book: widget.book, path: downloaded['path'] as String, initialPage: page ?? downloaded['page'] as int))); }
    } catch (e) { if (mounted) { message(context, e); } }
    finally { if (mounted) { setState(() => downloading = false); } }
  }
  Future<http.Request> _pdfRequest(Api api) async {
    // A streamed request avoids retaining an entire textbook in memory.
    return makePdfRequest('$apiBase/v1/books/${widget.book.id}/pdf', await api.token());
  }
  void _tutor(String mode, [String? chapter]) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => TutorScreen(book: widget.book, mode: mode, chapter: chapter)));
  @override Widget build(BuildContext context) {
    final b = widget.book; final (icon, color) = subjectStyle(b.id);
    return Scaffold(appBar: AppBar(title: Text(b.title), actions: [IconButton(tooltip: 'منبع و اجازه استفاده', onPressed: () => sourceDialog(context, b), icon: const Icon(Icons.info_outline))]),
      body: ListView(padding: const EdgeInsets.all(22), children: [
        Container(padding: const EdgeInsets.all(26), decoration: BoxDecoration(color: color.withValues(alpha: .10), borderRadius: BorderRadius.circular(28)), child: Row(children: [Icon(icon, color: color, size: 56), const SizedBox(width: 20), Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(b.title, style: const TextStyle(fontSize: 25, fontWeight: FontWeight.bold)), const SizedBox(height: 8), const Text('صنف دوازدهم · وزارت معارف')]))])), const SizedBox(height: 20),
        FilledButton.icon(onPressed: downloading ? null : () => _read(), icon: downloading ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.chrome_reader_mode_outlined), label: Text(downloading ? 'در حال دریافت…' : 'خواندن کتاب / دریافت آفلاین')), const SizedBox(height: 16),
        if (!b.ready) const EmptyState(icon: Icons.fact_check_outlined, title: 'کتاب هنوز فعال نشده است', description: 'پیوند این کتاب در فهرست رسمی پیدا شده است. اجازه استفاده، نسخه، زبان، فصل‌ها و کامل بودن صفحات هنوز تأیید نشده‌اند. محتوای تأییدنشده به آموزگار فرستاده نمی‌شود.'),
        if (b.ready) ...[
          Wrap(spacing: 8, runSpacing: 8, children: [for (final entry in {'ask': 'پرسش از آموزگار', 'summary': 'خلاصه', 'solve': 'حل مسئله', 'exam': 'آمادگی امتحان'}.entries) ActionChip(label: Text(entry.value), onPressed: () => _tutor(entry.key))]), const SizedBox(height: 24),
          const Text('فصل‌به‌فصل پیش برو', style: TextStyle(fontSize: 21, fontWeight: FontWeight.bold)), const SizedBox(height: 12),
          if (error != null) ...[Text(error!), TextButton(onPressed: _load, child: const Text('کوشش دوباره'))]
          else if (chapters == null) const Center(child: CircularProgressIndicator())
          else if (chapters!.isEmpty) const Text('فصل تأییدشده موجود نیست.')
          else for (final c in chapters!) Card(child: ListTile(title: Text(c['chapter'] as String), subtitle: Text('صفحات PDF ${c['first_page']}–${c['last_page']}'), onTap: () => _tutor('teach', c['chapter'] as String), trailing: PopupMenuButton<String>(onSelected: (action) {
            if (action == 'read') { _read(page: c['first_page'] as int); }
            else if (action == 'mcq' || action == 'descriptive') { Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => QuizScreen(book: b, chapter: c['chapter'] as String, kind: action))); }
            else { _tutor(action, c['chapter'] as String); }
          }, itemBuilder: (_) => const [PopupMenuItem(value: 'read', child: Text('خواندن فصل')), PopupMenuItem(value: 'summary', child: Text('خلاصه فصل')), PopupMenuItem(value: 'mcq', child: Text('آزمون چهارگزینه‌ای')), PopupMenuItem(value: 'descriptive', child: Text('آزمون تشریحی'))]))),
        ],
      ]));
  }
}

Future<void> sourceDialog(BuildContext context, Book book) => showDialog<void>(context: context, builder: (context) => AlertDialog(title: const Text('منبع کتاب'), content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [Text(book.title), const SizedBox(height: 12), SelectableText(book.url, textDirection: TextDirection.ltr), const SizedBox(height: 12), Text(book.ready ? 'اجازه استفاده و بازبینی محتوا ثبت شده است.' : 'مجوز بازنشر یا استفاده در هوش مصنوعی تأیید نشده است. دسترسی عمومی به معنای اجازه بازنشر نیست.'), const SizedBox(height: 12), Text('وضعیت: ${book.status}') ])), actions: [TextButton(onPressed: () async { await Clipboard.setData(ClipboardData(text: book.url)); }, child: const Text('کاپی پیوند')), TextButton(onPressed: () => Navigator.pop(context), child: const Text('بستن'))]));

class TutorScreen extends ConsumerStatefulWidget {
  final Book book;
  final String mode;
  final String? chapter;
  const TutorScreen({super.key, required this.book, this.mode = 'ask', this.chapter});
  @override ConsumerState<TutorScreen> createState() => _TutorState();
}
class _TutorState extends ConsumerState<TutorScreen> {
  final input = TextEditingController();
  final scroll = ScrollController();
  final items = <Map<String, dynamic>>[];
  bool busy = false;
  String level = 'standard';
  @override void initState() { super.initState(); if (widget.mode != 'ask') { input.text = '${widget.mode == 'summary' ? 'خلاصه' : widget.mode == 'exam' ? 'آمادگی امتحان' : widget.mode == 'solve' ? 'حل مسئله مرحله به مرحله' : 'تدریس'}: ${widget.chapter ?? widget.book.title}'; } }
  @override void dispose() { input.dispose(); scroll.dispose(); super.dispose(); }
  Future<void> send() async {
    final question = input.text.trim(); if (question.length < 2 || busy) { return; }
    setState(() => busy = true);
    try {
      final data = await ref.read(apiProvider).request('/v1/tutor', body: {'question': question, 'book_id': widget.book.id, 'chapter': widget.chapter, 'mode': widget.mode, 'level': level});
      final id = await ref.read(storeProvider).add(widget.book.id, question, data);
      if (mounted) { setState(() { items.add({'id': id, 'question': question, 'data': data, 'saved': false}); input.clear(); }); ref.invalidate(historyProvider); WidgetsBinding.instance.addPostFrameCallback((_) { if (scroll.hasClients) { scroll.animateTo(scroll.position.maxScrollExtent, duration: const Duration(milliseconds: 250), curve: Curves.easeOut); } }); }
    } catch (e) { if (mounted) { message(context, e); } }
    finally { if (mounted) { setState(() => busy = false); } }
  }
  @override Widget build(BuildContext context) => Scaffold(appBar: AppBar(title: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [const Text('آموزگار من'), Text('${widget.book.title}${widget.chapter == null ? '' : ' · ${widget.chapter}'}', style: const TextStyle(fontSize: 12))])),
    body: SafeArea(child: Column(children: [
      Padding(padding: const EdgeInsets.symmetric(horizontal: 20), child: Row(children: [const Icon(Icons.tune, size: 18), const SizedBox(width: 8), const Text('سطح توضیح'), const Spacer(), DropdownButton<String>(value: level, underline: const SizedBox(), items: const [DropdownMenuItem(value: 'simple', child: Text('ساده')), DropdownMenuItem(value: 'standard', child: Text('معمولی')), DropdownMenuItem(value: 'advanced', child: Text('پیشرفته'))], onChanged: busy ? null : (v) => setState(() => level = v!))])),
      Expanded(child: items.isEmpty ? const EmptyState(icon: Icons.auto_awesome, title: 'با پرسیدن آغاز کن', description: 'سوال خود را درباره همین کتاب بنویس. پاسخ همراه با فصل و صفحه منبع ارائه می‌شود. هر پرسش مستقل است؛ برای پیگیری، موضوع را دوباره ذکر کن.') : ListView.builder(controller: scroll, padding: const EdgeInsets.all(20), itemCount: items.length, itemBuilder: (context, i) {
        final item = items[i];
        return Padding(padding: const EdgeInsets.only(bottom: 22), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(padding: const EdgeInsets.all(18), decoration: BoxDecoration(color: Theme.of(context).colorScheme.primaryContainer, borderRadius: BorderRadius.circular(20)), child: Text(item['question'] as String)), const SizedBox(height: 12),
          Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [const Row(children: [BrandMark(size: 28), SizedBox(width: 8), Text('DarsAI', style: TextStyle(fontWeight: FontWeight.bold))]), const SizedBox(height: 16),
            AnswerView(item['data'] as Map<String, dynamic>, onCitation: (c) => citationDialog(context, c)),
            Row(children: [IconButton(tooltip: 'ذخیره پاسخ', icon: Icon(item['saved'] == true ? Icons.bookmark : Icons.bookmark_border), onPressed: () async { try { await ref.read(storeProvider).save(item['id'] as int, item['saved'] != true); if (mounted) { setState(() => item['saved'] = item['saved'] != true); ref.invalidate(historyProvider); } } catch (e) { if (context.mounted) { message(context, e); } } }),
              IconButton(tooltip: 'کاپی پاسخ', icon: const Icon(Icons.copy_outlined, size: 20), onPressed: () => Clipboard.setData(ClipboardData(text: jsonEncode(item['data']))))]),
          ]))),
        ]));
      })),
      if (busy) const LinearProgressIndicator(minHeight: 2),
      Padding(padding: const EdgeInsets.all(16), child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [Expanded(child: TextField(controller: input, maxLength: 1800, minLines: 1, maxLines: 5, decoration: const InputDecoration(hintText: 'سوالت را اینجا بنویس…', counterText: ''), onSubmitted: (_) => send())), const SizedBox(width: 10), IconButton.filled(onPressed: busy ? null : send, tooltip: 'فرستادن سوال', icon: const Icon(Icons.arrow_upward_rounded))])),
    ])));
}

Future<void> citationDialog(BuildContext context, Map<String, dynamic> c) => showDialog<void>(context: context, builder: (context) => AlertDialog(title: Text(c['textbook'] as String), content: SelectableText('${c['chapter']}\nصفحه PDF: ${c['pdf_page']}\nصفحه چاپی: ${c['printed_page'] ?? 'ثبت نشده'}\n\n${c['source_url']}'), actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('بستن'))]));

class HistoryScreen extends ConsumerStatefulWidget {
  const HistoryScreen({super.key});
  @override ConsumerState<HistoryScreen> createState() => _HistoryState();
}
class _HistoryState extends ConsumerState<HistoryScreen> {
  bool saved = false;
  @override Widget build(BuildContext context) {
    final history = ref.watch(historyProvider(saved));
    return Column(children: [
      Padding(padding: const EdgeInsets.all(20), child: SegmentedButton<bool>(
        segments: const [
          ButtonSegment(value: false, label: Text('همه گفتگوها'), icon: Icon(Icons.chat_outlined)),
          ButtonSegment(value: true, label: Text('ذخیره‌شده'), icon: Icon(Icons.bookmark_outline)),
        ], selected: {saved}, onSelectionChanged: (v) => setState(() => saved = v.first))),
      Expanded(child: history.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => EmptyState(icon: Icons.error_outline, title: 'تاریخچه باز نشد', description: '$e'),
        data: (items) => items.isEmpty
          ? const EmptyState(icon: Icons.forum_outlined, title: 'صفحه تازه یادگیری تو', description: 'گفتگوها و پاسخ‌های ذخیره‌شده در همین دستگاه نگهداری می‌شوند.')
          : ListView.builder(itemCount: items.length, padding: const EdgeInsets.symmetric(horizontal: 20), itemBuilder: (context, i) {
            final item = items[i];
            return Padding(padding: const EdgeInsets.only(bottom: 10), child: Card(child: ListTile(
              title: Text(item.question, maxLines: 2, overflow: TextOverflow.ellipsis),
              subtitle: Text(item.created.substring(0, 10)),
              leading: const Icon(Icons.chat_bubble_outline_rounded),
              trailing: IconButton(tooltip: 'ذخیره پاسخ', icon: Icon(item.saved ? Icons.bookmark : Icons.bookmark_border), onPressed: () async {
                try { await ref.read(storeProvider).save(item.id!, !item.saved); ref.invalidate(historyProvider); }
                catch (e) { if (context.mounted) { message(context, e); } }
              }),
              onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => Scaffold(
                appBar: AppBar(title: const Text('گفتگوی ذخیره‌شده')),
                body: ListView(padding: const EdgeInsets.all(24), children: [
                  Text(item.question, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 20)),
                  const SizedBox(height: 24),
                  AnswerView(item.response, onCitation: (c) => citationDialog(context, c)),
                ]),
              ))),
            )));
          }),
      )),
    ]);
  }
}

class ProgressScreen extends ConsumerWidget {
  const ProgressScreen({super.key});
  @override Widget build(BuildContext context, WidgetRef ref) => ref.watch(progressProvider).when(loading: () => const Center(child: CircularProgressIndicator()), error: (e, _) => Text('$e'), data: (rows) {
    if (rows.isEmpty) { return const EmptyState(icon: Icons.insights_rounded, title: 'پیشرفت از اولین تمرین آغاز می‌شود', description: 'یک فصل را بخوان و در آزمون آن شرکت کن. نتیجه‌ها به صورت محلی در دستگاهت ثبت می‌شوند.'); }
    final correct = rows.fold<int>(0, (n, r) => n + (r['score'] as int));
    final total = rows.fold<int>(0, (n, r) => n + (r['total'] as int));
    return ListView(padding: const EdgeInsets.all(24), children: [const Text('مسیر یادگیری تو', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)), const SizedBox(height: 24),
      Card(child: Padding(padding: const EdgeInsets.all(24), child: Column(children: [Text('${(100 * correct / total).round()}٪', style: const TextStyle(fontSize: 48, fontWeight: FontWeight.bold, color: Color(0xFF4F46E5))), const Text('پاسخ درست در تمرین‌ها'), const SizedBox(height: 16), LinearProgressIndicator(value: correct / total, minHeight: 8, borderRadius: BorderRadius.circular(8)), const SizedBox(height: 12), Text('${rows.length} آزمون · $total سوال')]))), const SizedBox(height: 24),
      for (final row in rows) ListTile(leading: const Icon(Icons.task_alt, color: Color(0xFF10B981)), title: Text(row['chapter'] as String), subtitle: Text((row['created'] as String).substring(0, 10)), trailing: Text('${row['score']}/${row['total']}')),
    ]);
  });
}

class QuizScreen extends ConsumerStatefulWidget {
  final Book book;
  final String chapter, kind;
  const QuizScreen({super.key, required this.book, required this.chapter, required this.kind});
  @override ConsumerState<QuizScreen> createState() => _QuizState();
}
class _QuizState extends ConsumerState<QuizScreen> {
  Map<String, dynamic>? quiz, result;
  final answers = <String>[];
  String? error;
  bool busy = false;
  @override void initState() { super.initState(); _load(); }
  Future<void> _load() async {
    setState(() { busy = true; error = null; });
    try {
      final data = await ref.read(apiProvider).request('/v1/quizzes', body: {'question': widget.chapter, 'book_id': widget.book.id, 'chapter': widget.chapter, 'kind': widget.kind});
      if (mounted) { setState(() { quiz = data; answers.clear(); answers.addAll(List.filled((data['questions'] as List).length, '')); }); }
    } catch (e) { if (mounted) { setState(() => error = '$e'); } }
    finally { if (mounted) { setState(() => busy = false); } }
  }
  Future<void> _grade() async {
    if (answers.any((a) => a.trim().isEmpty)) { message(context, 'به همه سوال‌ها پاسخ بدهید.'); return; }
    setState(() => busy = true);
    try {
      final data = await ref.read(apiProvider).request('/v1/quizzes/${quiz!['id']}/grade', body: {'answers': answers});
      await ref.read(storeProvider).record(widget.book.id, widget.chapter, data['score'] as int, data['total'] as int);
      if (mounted) { setState(() => result = data); ref.invalidate(progressProvider); }
    } catch (e) { if (mounted) { message(context, e); } }
    finally { if (mounted) { setState(() => busy = false); } }
  }
  @override Widget build(BuildContext context) => Scaffold(appBar: AppBar(title: Text('تمرین · ${widget.chapter}')), body: quiz == null ? error != null ? EmptyState(icon: Icons.error_outline, title: 'آزمون آماده نشد', description: error!, action: TextButton(onPressed: _load, child: const Text('کوشش دوباره'))) : const Center(child: CircularProgressIndicator()) : ListView(padding: const EdgeInsets.all(24), children: [
    if (result != null) ...[Text('نتیجه: ${result!['score']} از ${result!['total']}', style: const TextStyle(fontSize: 30, fontWeight: FontWeight.bold)), Text(result!['notice'] as String), const SizedBox(height: 24)],
    for (var i = 0; i < (quiz!['questions'] as List).length; i++) Padding(padding: const EdgeInsets.only(bottom: 24), child: Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text('${i + 1}. ${quiz!['questions'][i]['prompt']}', style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18)), const SizedBox(height: 12),
      if (widget.kind == 'mcq') for (var j = 0; j < 4; j++) ListTile(contentPadding: EdgeInsets.zero, leading: Icon(answers[i] == '$j' ? Icons.radio_button_checked : Icons.radio_button_off, color: Theme.of(context).colorScheme.primary), title: FormulaText(quiz!['questions'][i]['options'][j] as String), onTap: busy || result != null ? null : () => setState(() => answers[i] = '$j'))
      else TextField(enabled: !busy && result == null, maxLines: 5, maxLength: 2000, onChanged: (v) => answers[i] = v, decoration: const InputDecoration(hintText: 'پاسخ خود را بنویسید…')),
      if (result != null) ...[const Divider(), Text(result!['results'][i]['feedback'] as String), const SizedBox(height: 8), Text(widget.kind == 'mcq' ? 'گزینه درست: ${(int.parse(result!['results'][i]['correct_answer'] as String)) + 1}' : 'پاسخ معیار: ${result!['results'][i]['correct_answer']}'), for (final c in result!['results'][i]['citations'] as List) TextButton(onPressed: () => citationDialog(context, c as Map<String, dynamic>), child: Text('${c['textbook']} · صفحه PDF ${c['pdf_page']}'))],
    ])))),
    if (result == null) FilledButton(onPressed: busy ? null : _grade, child: Text(busy ? 'در حال بررسی…' : 'بررسی پاسخ‌ها')),
  ]));
}

class ReaderScreen extends ConsumerStatefulWidget {
  final Book book;
  final String path;
  final int initialPage;
  const ReaderScreen({super.key, required this.book, required this.path, this.initialPage = 1});
  @override ConsumerState<ReaderScreen> createState() => _ReaderState();
}
class _ReaderState extends ConsumerState<ReaderScreen> {
  late final PdfControllerPinch controller;
  late int page;
  @override void initState() { super.initState(); page = widget.initialPage; controller = PdfControllerPinch(document: PdfDocument.openFile(widget.path), initialPage: page); }
  @override void dispose() { controller.dispose(); super.dispose(); }
  @override Widget build(BuildContext context) => Scaffold(appBar: AppBar(title: Text('${widget.book.title} · $page'), actions: [IconButton(tooltip: 'نشان‌گذاری صفحه', icon: const Icon(Icons.bookmark_add_outlined), onPressed: () async { try { await ref.read(storeProvider).bookmark(widget.book.id, page); if (context.mounted) { message(context, 'صفحه نشان‌گذاری شد.'); } } catch (e) { if (context.mounted) { message(context, e); } } }), IconButton(tooltip: 'صفحه‌های نشان‌گذاری‌شده', icon: const Icon(Icons.bookmarks_outlined), onPressed: () async {
    final marks = await ref.read(storeProvider).bookmarks(widget.book.id);
    if (!context.mounted) { return; }
    final selected = await showModalBottomSheet<int>(context: context, showDragHandle: true, builder: (context) => marks.isEmpty ? const EmptyState(icon: Icons.bookmark_outline, title: 'هنوز نشانی نیست', description: 'صفحه دلخواه خود را نشان‌گذاری کنید.') : ListView(children: [for (final p in marks) ListTile(title: Text('صفحه PDF $p'), onTap: () => Navigator.pop(context, p))]));
    if (selected != null) { await controller.animateToPage(pageNumber: selected); }
  })]), body: Directionality(textDirection: TextDirection.ltr, child: PdfViewPinch(controller: controller, onPageChanged: (p) { setState(() => page = p); ref.read(storeProvider).readingPage(widget.book.id, p).catchError((_) {}); }, onDocumentError: (e) => message(context, 'کتاب باز نشد: $e'))));
}

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});
  @override ConsumerState<SettingsScreen> createState() => _SettingsState();
}
class _SettingsState extends ConsumerState<SettingsScreen> {
  final email = TextEditingController(), password = TextEditingController();
  bool busy = false, signed = false;
  @override void initState() { super.initState(); ref.read(apiProvider).signedIn().then((v) { if (mounted) { setState(() => signed = v); } }); }
  @override void dispose() { email.dispose(); password.dispose(); super.dispose(); }
  Future<void> login(bool signup) async {
    if (!email.text.contains('@') || password.text.length < 8) { message(context, 'ایمیل معتبر و رمز حداقل ۸ حرف وارد کنید.'); return; }
    setState(() => busy = true);
    try { await ref.read(apiProvider).login(email.text, password.text, signup: signup); if (mounted) { setState(() => signed = true); password.clear(); message(context, 'وارد حساب شدید.'); } }
    catch (e) { if (mounted) { message(context, e); } }
    finally { if (mounted) { setState(() => busy = false); } }
  }
  Future<void> erase() async {
    final confirmed = await showDialog<bool>(context: context, builder: (context) => AlertDialog(title: const Text('پاک کردن داده‌ها؟'), content: const Text('گفتگوها، پاسخ‌ها، پیشرفت و کتاب‌های دریافت‌شده از این دستگاه و آزمون‌های ذخیره‌شده از سرور پاک می‌شوند. حساب ایمیل باقی می‌ماند.'), actions: [TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('انصراف')), FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('پاک کردن'))]));
    if (confirmed != true || !mounted) { return; }
    setState(() => busy = true);
    try {
      if (signed) { await ref.read(apiProvider).request('/v1/account/data', delete: true); }
      final dir = await getApplicationDocumentsDirectory();
      for (final file in dir.listSync().whereType<File>()) { if (file.path.endsWith('.pdf') || file.path.endsWith('.part')) { await file.delete(); } }
      await ref.read(storeProvider).clear(); ref.invalidate(historyProvider); ref.invalidate(progressProvider);
      if (mounted) { message(context, 'داده‌های یادگیری پاک شدند.'); }
    } catch (e) { if (mounted) { message(context, e); } }
    finally { if (mounted) { setState(() => busy = false); } }
  }
  @override Widget build(BuildContext context) => Scaffold(appBar: AppBar(title: const Text('حساب و تنظیمات')), body: ListView(padding: const EdgeInsets.all(24), children: [
    SwitchListTile(title: const Text('حالت تاریک'), secondary: const Icon(Icons.dark_mode_outlined), value: ref.watch(darkProvider), onChanged: (v) async { ref.read(darkProvider.notifier).state = v; await ref.read(storeProvider).setSetting('dark', '$v'); }), const SizedBox(height: 24),
    if (!signed) ...[const Text('حساب یادگیری', style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold)), const SizedBox(height: 12), const Text('برای آموزگار و آزمون آنلاین وارد شوید. کتاب‌های دریافت‌شده بدون انترنت باز می‌شوند.'), const SizedBox(height: 20),
      TextField(controller: email, keyboardType: TextInputType.emailAddress, textDirection: TextDirection.ltr, autofillHints: const [AutofillHints.email], decoration: const InputDecoration(labelText: 'ایمیل')), const SizedBox(height: 12),
      TextField(controller: password, obscureText: true, textDirection: TextDirection.ltr, autofillHints: const [AutofillHints.password], decoration: const InputDecoration(labelText: 'رمز عبور')), const SizedBox(height: 20),
      FilledButton(onPressed: busy ? null : () => login(false), child: Text(busy ? 'لطفاً منتظر بمانید…' : 'ورود به حساب')), TextButton(onPressed: busy ? null : () => login(true), child: const Text('ساخت حساب تازه')),
    ] else OutlinedButton.icon(onPressed: busy ? null : () async { try { await ref.read(apiProvider).logout(); if (mounted) { setState(() => signed = false); } } catch (e) { if (context.mounted) { message(context, e); } } }, icon: const Icon(Icons.logout), label: const Text('خروج از حساب')),
    const Divider(height: 48), const Text('حریم خصوصی', style: TextStyle(fontSize: 21, fontWeight: FontWeight.bold)), const SizedBox(height: 12),
    const Text('گفتگوها و پیشرفت در حافظه محلی دستگاه نگهداری می‌شوند. سوال و بخش‌های مرتبط کتاب برای تولید پاسخ به سرور و Groq فرستاده می‌شوند. نام، شماره تماس یا معلومات شخصی خود را در سوال ننویسید. تاریخچه محلی رمزگذاری نشده است و با حذف برنامه پاک می‌شود. هیچ اعلان تبلیغاتی یا ابزار تحلیل رفتار فعال نیست.', style: TextStyle(height: 1.9)), const SizedBox(height: 16),
    OutlinedButton.icon(onPressed: busy ? null : erase, icon: const Icon(Icons.delete_outline), label: const Text('پاک کردن داده‌های یادگیری')),
    const Divider(height: 48), const Center(child: BrandMark(size: 60)), const SizedBox(height: 16), const Text('DarsAI\nRadman Labs', textAlign: TextAlign.center, style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold, height: 1.8)), const SizedBox(height: 10),
    const Text('هر درس، یک قدم به سوی آینده\nبنیان‌گذار: روح‌الله رادمان\nRohullah Radman', textAlign: TextAlign.center, style: TextStyle(height: 1.8)), const SizedBox(height: 16), Text('نسخه ۱.۰.۰ · ${ref.read(apiProvider).configured ? 'سرور تنظیم شده' : 'سرور تنظیم نشده'}', textAlign: TextAlign.center, style: TextStyle(color: Theme.of(context).hintColor)),
  ]));
}
