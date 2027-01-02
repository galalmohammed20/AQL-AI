import 'package:ai/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main(){
  testWidgets('Workspace opens disconnected and exposes connection settings', (tester) async {
    await tester.pumpWidget(const AqlApp());
    await tester.pumpAndSettle();
    expect(find.text('Connect to your AQL AI server'),findsOneWidget);
    await tester.tap(find.text('Connection settings'));
    await tester.pumpAndSettle();
    expect(find.text('Server origin'),findsOneWidget);
    expect(find.text('Backend API key'),findsOneWidget);
    expect(find.byWidgetPredicate((widget)=>widget is TextField&&widget.obscureText),findsOneWidget);
  });
  testWidgets('Arabic language toggle and no connected history by default', (tester) async {
    await tester.pumpWidget(const AqlApp());
    await tester.pumpAndSettle();
    await tester.tap(find.text('Settings'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Arabic interface'),100,
      scrollable:find.descendant(of:find.byType(ListView),matching:find.byType(Scrollable)).first);
    await tester.tap(find.text('Arabic interface'));
    await tester.pumpAndSettle();
    expect(find.text('الإعدادات'),findsOneWidget);
    expect(find.text('عنوان الخادم'),findsOneWidget);
    expect(tester.takeException(),isNull);
  });
}
