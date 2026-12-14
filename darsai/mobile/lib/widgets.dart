import 'package:flutter/material.dart';
import 'package:flutter_math_fork/flutter_math.dart';
import 'models.dart';

void message(BuildContext context, Object error) {
  if (!context.mounted) { return; }
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.toString()), behavior: SnackBarBehavior.floating));
}

class BrandMark extends StatelessWidget {
  final double size;
  const BrandMark({super.key, this.size = 44});
  @override Widget build(BuildContext context) => Container(width: size, height: size,
    decoration: BoxDecoration(color: const Color(0xFF4F46E5), borderRadius: BorderRadius.circular(size * .3)),
    child: Stack(alignment: Alignment.center, children: [Icon(Icons.auto_stories_rounded, color: Colors.white, size: size * .55),
      Positioned(top: size * .1, right: size * .1, child: Icon(Icons.auto_awesome, color: const Color(0xFF6EE7B7), size: size * .26))]));
}

(IconData, Color) subjectStyle(String id) {
  if (id.contains('math')) { return (Icons.functions_rounded, const Color(0xFF4F46E5)); }
  if (id.contains('phys')) { return (Icons.bolt_rounded, const Color(0xFFEA8A23)); }
  if (id.contains('chem')) { return (Icons.science_rounded, const Color(0xFF9B51D5)); }
  if (id.contains('bio')) { return (Icons.eco_rounded, const Color(0xFF059669)); }
  if (id.contains('computer')) { return (Icons.memory_rounded, const Color(0xFF2563EB)); }
  if (id.contains('geog')) { return (Icons.public_rounded, const Color(0xFF0891B2)); }
  if (id.contains('history')) { return (Icons.account_balance_rounded, const Color(0xFFB7791F)); }
  if (id.contains('islam') || id.contains('tafseer')) { return (Icons.mosque_rounded, const Color(0xFF0D9488)); }
  return (Icons.menu_book_rounded, const Color(0xFFDB6186));
}

class BookCard extends StatelessWidget {
  final Book book;
  final VoidCallback onTap;
  const BookCard({super.key, required this.book, required this.onTap});
  @override Widget build(BuildContext context) {
    final (icon, color) = subjectStyle(book.id);
    return Card(child: InkWell(onTap: onTap, borderRadius: BorderRadius.circular(24),
      child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.start,
        children: [Container(padding: const EdgeInsets.all(12), decoration: BoxDecoration(color: color.withValues(alpha: .10), borderRadius: BorderRadius.circular(16)), child: Icon(icon, color: color, size: 30)),
          const Spacer(), Text(book.title, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
          const SizedBox(height: 6), Row(children: [Icon(book.ready ? Icons.verified_outlined : Icons.lock_outline_rounded, size: 13, color: book.ready ? const Color(0xFF059669) : Theme.of(context).hintColor), const SizedBox(width: 4),
            Expanded(child: Text(book.ready ? 'آماده یادگیری' : 'در انتظار اجازه', style: TextStyle(fontSize: 11, color: Theme.of(context).hintColor)))]),
        ]))));
  }
}

class FormulaText extends StatelessWidget {
  final String text;
  const FormulaText(this.text, {super.key});
  @override Widget build(BuildContext context) {
    final expressions = RegExp(r'\$\$([\s\S]*?)\$\$|\$([^\$\n]+)\$');
    final widgets = <Widget>[];
    var offset = 0;
    for (final match in expressions.allMatches(text)) {
      if (match.start > offset) { widgets.add(Text(text.substring(offset, match.start), style: const TextStyle(height: 1.9, fontSize: 16))); }
      widgets.add(SingleChildScrollView(scrollDirection: Axis.horizontal, child: Directionality(textDirection: TextDirection.ltr,
        child: Padding(padding: const EdgeInsets.symmetric(vertical: 12), child: Math.tex(match.group(1) ?? match.group(2)!, textStyle: TextStyle(fontSize: 20, color: Theme.of(context).colorScheme.onSurface), onErrorFallback: (_) => Text(match.group(0)!))))));
      offset = match.end;
    }
    if (offset < text.length) { widgets.add(Text(text.substring(offset), style: const TextStyle(height: 1.9, fontSize: 16))); }
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: widgets);
  }
}

class AnswerView extends StatelessWidget {
  final Map<String, dynamic> data;
  final void Function(Map<String, dynamic>)? onCitation;
  const AnswerView(this.data, {super.key, this.onCitation});
  @override Widget build(BuildContext context) {
    if (data['abstained'] == true) { return Text(data['message'] as String, style: const TextStyle(height: 1.8)); }
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      for (final section in data['sections'] as List? ?? []) ...[
        FormulaText(section['text'] as String), const SizedBox(height: 8),
        Wrap(spacing: 6, runSpacing: 4, children: [for (final citation in section['citations'] as List)
          ActionChip(avatar: const Icon(Icons.menu_book_outlined, size: 15), label: Text('${citation['textbook']} · ${citation['chapter']} · PDF ${citation['pdf_page']}', style: const TextStyle(fontSize: 11)), onPressed: () => onCitation?.call(citation as Map<String, dynamic>))]),
        const SizedBox(height: 16),
      ],
      Text(data['notice'] as String? ?? '', style: TextStyle(fontSize: 11, color: Theme.of(context).hintColor)),
    ]);
  }
}

class EmptyState extends StatelessWidget {
  final IconData icon;
  final String title, description;
  final Widget? action;
  const EmptyState({super.key, required this.icon, required this.title, required this.description, this.action});
  @override Widget build(BuildContext context) => Center(child: Padding(padding: const EdgeInsets.all(32), child: Column(mainAxisSize: MainAxisSize.min,
    children: [Icon(icon, size: 54, color: Theme.of(context).colorScheme.primary), const SizedBox(height: 20),
      Text(title, style: const TextStyle(fontSize: 21, fontWeight: FontWeight.bold), textAlign: TextAlign.center), const SizedBox(height: 10),
      Text(description, textAlign: TextAlign.center, style: TextStyle(height: 1.8, color: Theme.of(context).hintColor)), if (action != null) ...[const SizedBox(height: 20), action!]])));
}
