import 'package:flutter_test/flutter_test.dart';
import 'package:darsai/models.dart';

void main() {
  test('catalogue presence never implies content availability', () {
    final book = Book.fromJson({'id': 'fixture', 'title': 'Fixture', 'source_url': 'https://example.invalid/book', 'approved_for_rag': true, 'verification': {'complete': false}});
    expect(book.ready, false);
    expect(book.distributable, false);
  });
}
