import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:aven_ai/app/app.dart';

void main() {
  testWidgets('Aven AI dashboard renders', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(1280, 900);
    tester.view.devicePixelRatio = 1.0;

    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const AvenApp());

    expect(find.text('AVEN AI'), findsOneWidget);
  });
}
