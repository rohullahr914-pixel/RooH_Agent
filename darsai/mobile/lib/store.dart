import 'dart:convert';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';
import 'models.dart';

class LocalStore {
  Database? _db;
  Future<Database> get db async => _db ??= await openDatabase(
    p.join(await getDatabasesPath(), 'darsai.db'), version: 1,
    onCreate: (d, _) async {
      await d.execute('CREATE TABLE entries(id INTEGER PRIMARY KEY, book_id TEXT, question TEXT, answer TEXT, created TEXT, saved INTEGER DEFAULT 0)');
      await d.execute('CREATE TABLE progress(id INTEGER PRIMARY KEY, book_id TEXT, chapter TEXT, score INTEGER, total INTEGER, created TEXT)');
      await d.execute('CREATE TABLE downloads(book_id TEXT PRIMARY KEY, path TEXT, page INTEGER DEFAULT 1)');
      await d.execute('CREATE TABLE settings(k TEXT PRIMARY KEY, v TEXT)');
      await d.execute('CREATE TABLE bookmarks(book_id TEXT, page INTEGER, PRIMARY KEY(book_id,page))');
    });
  Future<int> add(String bookId, String question, Map<String, dynamic> response) async =>
    (await db).insert('entries', {'book_id': bookId, 'question': question,
      'answer': jsonEncode(response), 'created': DateTime.now().toIso8601String(), 'saved': 0});
  Future<List<Entry>> history({bool saved = false}) async =>
    (await (await db).query('entries', where: saved ? 'saved=1' : null, orderBy: 'id DESC', limit: 200)).map(Entry.fromRow).toList();
  Future<void> save(int id, bool saved) async { await (await db).update('entries', {'saved': saved ? 1 : 0}, where: 'id=?', whereArgs: [id]); }
  Future<void> record(String book, String chapter, int score, int total) async { await (await db).insert('progress', {'book_id': book, 'chapter': chapter, 'score': score, 'total': total, 'created': DateTime.now().toIso8601String()}); }
  Future<List<Map<String, Object?>>> progress() async => (await db).query('progress', orderBy: 'id DESC', limit: 200);
  Future<void> download(String book, String path) async { await (await db).insert('downloads', {'book_id': book, 'path': path, 'page': 1}, conflictAlgorithm: ConflictAlgorithm.replace); }
  Future<Map<String, Object?>?> downloaded(String book) async {
    final rows = await (await db).query('downloads', where: 'book_id=?', whereArgs: [book]);
    return rows.isEmpty ? null : rows.first;
  }
  Future<void> readingPage(String book, int page) async { await (await db).update('downloads', {'page': page}, where: 'book_id=?', whereArgs: [book]); }
  Future<void> bookmark(String book, int page) async { await (await db).insert('bookmarks', {'book_id': book, 'page': page}, conflictAlgorithm: ConflictAlgorithm.ignore); }
  Future<List<int>> bookmarks(String book) async => (await (await db).query('bookmarks', where: 'book_id=?', whereArgs: [book], orderBy: 'page')).map((r) => r['page'] as int).toList();
  Future<String?> setting(String key) async {
    final rows = await (await db).query('settings', where: 'k=?', whereArgs: [key]);
    return rows.isEmpty ? null : rows.first['v'] as String;
  }
  Future<void> setSetting(String key, String value) async { await (await db).insert('settings', {'k': key, 'v': value}, conflictAlgorithm: ConflictAlgorithm.replace); }
  Future<void> clear() async {
    final d = await db;
    await d.transaction((txn) async { for (final table in ['entries', 'progress', 'downloads', 'bookmarks', 'settings']) { await txn.delete(table); } });
  }
}
