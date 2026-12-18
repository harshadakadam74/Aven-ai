import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import 'settings_store.dart';

enum BackendStatus { connecting, connected, unavailable }

class HealthResult {
  const HealthResult({
    required this.status,
    required this.message,
  });

  final BackendStatus status;
  final String message;
}

class HealthService {
  HealthService({http.Client? client})
      : _client = client ?? http.Client();

  static const baseUrl = SettingsStore.defaultBaseUrl;
  static const timeout = Duration(seconds: 5);
  final http.Client _client;

  Future<HealthResult> check({String? serverBaseUrl}) async {
    try {
      final normalizedBaseUrl =
          (serverBaseUrl ?? baseUrl).replaceFirst(RegExp(r'/+$'), '');
      final response = await _client
          .get(Uri.parse('$normalizedBaseUrl/api/v1/health'))
          .timeout(timeout);

      if (response.statusCode != 200) {
        return const HealthResult(
          status: BackendStatus.unavailable,
          message: 'Backend Unavailable',
        );
      }

      final data = jsonDecode(utf8.decode(response.bodyBytes));
      if (data is Map && data['status'] == 'healthy') {
        return const HealthResult(
          status: BackendStatus.connected,
          message: 'Backend Connected',
        );
      }
    } on TimeoutException {
      return const HealthResult(
        status: BackendStatus.unavailable,
        message: 'Backend Unavailable',
      );
    } on SocketException {
      return const HealthResult(
        status: BackendStatus.unavailable,
        message: 'Backend Unavailable',
      );
    } on http.ClientException {
      return const HealthResult(
        status: BackendStatus.unavailable,
        message: 'Backend Unavailable',
      );
    } on FormatException {
      return const HealthResult(
        status: BackendStatus.unavailable,
        message: 'Backend Unavailable',
      );
    }

    return const HealthResult(
      status: BackendStatus.unavailable,
      message: 'Backend Unavailable',
    );
  }

  void close() => _client.close();
}
