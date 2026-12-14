import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:darsai/widgets.dart';

void main() {
  testWidgets('abstention is visible with no fake citation', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: Directionality(textDirection: TextDirection.rtl,
      child: AnswerView({'abstained': true, 'message': 'شواهد کافی موجود نیست', 'sections': []})))));
    expect(find.text('شواهد کافی موجود نیست'), findsOneWidget);
    expect(find.byType(ActionChip), findsNothing);
  });
  testWidgets('server citation includes exact PDF page and opens reference', (tester) async {
    Map<String, dynamic>? opened;
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: AnswerView({
      'sections': [{'text': 'Synthetic test only.', 'citations': [{'textbook': 'Fixture', 'chapter': 'Chapter', 'pdf_page': 14}]}]
    }, onCitation: (c) => opened = c))));
    expect(find.text('Fixture · Chapter · PDF 14'), findsOneWidget);
    await tester.tap(find.byType(ActionChip));
    expect(opened!['pdf_page'], 14);
  });
  testWidgets('math rendering tolerates malformed LaTeX', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: FormulaText(r'تمرین $\invalidcommand{x}$'))));
    expect(tester.takeException(), isNull);
  });
}
