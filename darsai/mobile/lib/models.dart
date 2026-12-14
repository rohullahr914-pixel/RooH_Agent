import 'dart:convert';

String normalizeDari(String value) => value.replaceAll('ي', 'ی').replaceAll('ك', 'ک')
  .replaceAll(RegExp('[\u064b-\u065f\u0670\u0640]'), '').trim().toLowerCase();

class Book {
  final String id, title, url, status;
  final String? sha256;
  final bool ready, distributable;
  const Book({required this.id, required this.title, required this.url,
    required this.status, required this.ready, required this.distributable, this.sha256});
  factory Book.fromJson(Map<String, dynamic> j) => Book(
    id: j['id'] as String, title: j['title'] as String,
    url: j['source_url'] as String, status: j['status'] as String? ?? '',
    ready: j['approved_for_rag'] == true && j['verification']?['complete'] == true,
    distributable: j['approved_for_distribution'] == true,
    sha256: j['sha256'] as String?);
}

class Entry {
  final int? id;
  final String bookId, question, answer, created;
  final bool saved;
  const Entry({this.id, required this.bookId, required this.question,
    required this.answer, required this.created, this.saved = false});
  factory Entry.fromRow(Map<String, Object?> row) => Entry(
    id: row['id'] as int, bookId: row['book_id'] as String,
    question: row['question'] as String, answer: row['answer'] as String,
    created: row['created'] as String, saved: row['saved'] == 1);
  Map<String, dynamic> get response => jsonDecode(answer) as Map<String, dynamic>;
}
