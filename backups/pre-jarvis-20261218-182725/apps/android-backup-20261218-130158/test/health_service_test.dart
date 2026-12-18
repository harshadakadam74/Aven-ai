import 'dart:convert';

import 'package:aven_ai/services/health_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('health service reports connected for healthy response', () async {
    final client = MockClient((request) async {
      expect(request.url.path, '/api/v1/health');
      return http.Response(
        jsonEncode({'status': 'healthy'}),
        200,
      );
    });
    final service = HealthService(client: client);

    final result = await service.check();

    expect(result.status, BackendStatus.connected);
    expect(result.message, 'Backend Connected');
  });

  test('health service reports unavailable for server error', () async {
    final client = MockClient((request) async {
      return http.Response('unavailable', 503);
    });
    final service = HealthService(client: client);

    final result = await service.check();

    expect(result.status, BackendStatus.unavailable);
    expect(result.message, 'Backend Unavailable');
  });
}
