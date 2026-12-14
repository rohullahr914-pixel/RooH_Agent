import 'dart:convert';
import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';
import 'package:darsai/store.dart';

void main() {
  late Directory directory;
  setUpAll(() async {
    sqfliteFfiInit(); databaseFactory = databaseFactoryFfi;
    directory = await Directory.systemTemp.createTemp('darsai-test-');
    await databaseFactory.setDatabasesPath(directory.path);
  });
  tearDownAll(() async { await directory.delete(recursive: true); });
  test('answers, saved state, scores and reading position survive store reopening', () async {
    final first = LocalStore();
    final id = await first.add('fixture', 'Synthetic question', {'sections': [], 'abstained': true, 'message': 'No textbook evidence'});
    await first.save(id, true);
    await first.record('fixture', 'Synthetic chapter', 2, 3);
    await first.download('fixture', '/synthetic/book.pdf');
    await first.readingPage('fixture', 14);
    await first.bookmark('fixture', 14);
    await first.bookmark('fixture', 14);
    await (await first.db).close();
    final reopened = LocalStore();
    expect((await reopened.history(saved: true)).single.question, 'Synthetic question');
    expect(jsonDecode((await reopened.history()).single.answer)['abstained'], true);
    expect((await reopened.progress()).single['score'], 2);
    expect((await reopened.downloaded('fixture'))!['page'], 14);
    expect(await reopened.bookmarks('fixture'), [14]);
    await reopened.clear();
    expect(await reopened.history(), isEmpty);
    expect(await reopened.progress(), isEmpty);
    expect(await reopened.bookmarks('fixture'), isEmpty);
    await (await reopened.db).close();
  });
}
