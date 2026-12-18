import 'package:flutter/material.dart';

import '../screens/dashboard_screen.dart';
import '../services/api_client.dart';
import '../services/settings_store.dart';
import '../state/chat_controller.dart';

class AvenApp extends StatefulWidget {
  const AvenApp({super.key});

  @override
  State<AvenApp> createState() => _AvenAppState();
}

class _AvenAppState extends State<AvenApp> {
  final _settings = SettingsStore();
  late final ChatController _controller = ChatController(_makeClient);

  /// Reads the latest saved settings for every message, so changes made in the
  /// Settings screen apply immediately.
  Future<ApiClient?> _makeClient() async {
    final s = await _settings.load();
    if (!s.isComplete) return null;
    return ApiClient(baseUrl: s.baseUrl, apiKey: s.apiKey);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Aven AI',
      debugShowCheckedModeBanner: false,
      themeMode: ThemeMode.dark,
      darkTheme: ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        scaffoldBackgroundColor: const Color(0xFF070B14),
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF22D3EE),
          brightness: Brightness.dark,
        ).copyWith(
          primary: const Color(0xFF22D3EE),
          secondary: const Color(0xFF9B8AFB),
          surface: const Color(0xFF0C1422),
          error: const Color(0xFFF87171),
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: Color(0xFF070B14),
          foregroundColor: Color(0xFFE8F2FF),
          elevation: 0,
          centerTitle: false,
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: const Color(0xFF0A111F),
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 14,
          ),
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFF20344A)),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFF20344A)),
          ),
          focusedBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFF22D3EE)),
          ),
        ),
      ),
      home: DashboardScreen(
        controller: _controller,
        settingsStore: _settings,
      ),
    );
  }
}
