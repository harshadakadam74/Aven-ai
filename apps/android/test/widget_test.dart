import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:aven_ai/app/app.dart';

void main() {
  testWidgets(
    'Aven AI dashboard opens the AI console on mobile',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;

      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(const AvenApp());

      expect(find.text('AVEN AI'), findsOneWidget);
      expect(find.text('Welcome to Aven'), findsOneWidget);
      expect(find.text('Android voice input'), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tester.tap(find.byTooltip('AI Console'));
      await tester.pump(const Duration(milliseconds: 400));
      expect(find.text('PERSONAL AI CONSOLE'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
