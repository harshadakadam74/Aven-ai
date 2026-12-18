import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../services/health_service.dart';
import '../services/settings_store.dart';
import '../state/chat_controller.dart';
import '../widgets/orb.dart';
import 'chat_screen.dart';
import 'settings_screen.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({
    super.key,
    required this.controller,
    SettingsStore? settingsStore,
  }) : _settingsStore = settingsStore;

  final ChatController controller;
  final SettingsStore? _settingsStore;

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  final HealthService _health = HealthService();
  late final SettingsStore _settingsStore =
      widget._settingsStore ?? SettingsStore();
  BackendStatus _status = BackendStatus.connecting;
  String _statusMessage = 'Connecting';

  @override
  void initState() {
    super.initState();
    _checkBackend();
  }

  @override
  void dispose() {
    _health.close();
    super.dispose();
  }

  Future<void> _checkBackend() async {
    setState(() {
      _status = BackendStatus.connecting;
      _statusMessage = 'Connecting';
    });
    late final HealthResult result;
    try {
      final settings = await _settingsStore.load();
      result = await _health.check(serverBaseUrl: settings.baseUrl);
    } on PlatformException {
      result = const HealthResult(
        status: BackendStatus.unavailable,
        message: 'Secure connection settings could not be read',
      );
    } on MissingPluginException {
      result = const HealthResult(
        status: BackendStatus.unavailable,
        message: 'Secure storage is unavailable on this device',
      );
    }
    if (!mounted) return;
    setState(() {
      _status = result.status;
      _statusMessage = result.message;
    });
  }

  Future<void> _openSettings() async {
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => SettingsScreen(store: _settingsStore),
      ),
    );
    if (mounted) await _checkBackend();
  }

  Color get _statusColor => switch (_status) {
        BackendStatus.connected => const Color(0xFF4ADE80),
        BackendStatus.connecting => const Color(0xFFFACC15),
        BackendStatus.unavailable => const Color(0xFFFB7185),
      };

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Row(
        children: [
          _Sidebar(
            onChat: () => Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => ChatScreen(controller: widget.controller),
              ),
            ),
            onSettings: _openSettings,
          ),
          Expanded(
            child: SafeArea(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Text(
                        'AVEN AI',
                        style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                              color: const Color(0xFF67E8F9),
                              letterSpacing: 4,
                              fontWeight: FontWeight.bold,
                            ),
                      ),
                    ),
                    const SizedBox(height: 18),
                    AvenOrb(state: AvenState.idle, size: 190),
                    const SizedBox(height: 12),
                    Text(
                      'Your Personal Intelligent Assistant',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 24),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 720),
                      child: Container(
                        padding: const EdgeInsets.all(18),
                        decoration: BoxDecoration(
                          color: const Color(0xFF111827),
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(color: const Color(0xFF164E63)),
                        ),
                        child: Column(
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Icon(Icons.circle, size: 12, color: _statusColor),
                                const SizedBox(width: 8),
                                Text(
                                  _statusMessage,
                                  style: const TextStyle(fontWeight: FontWeight.bold),
                                ),
                              ],
                            ),
                            const SizedBox(height: 14),
                            FilledButton.icon(
                              onPressed:
                                  _status == BackendStatus.connecting ? null : _checkBackend,
                              icon: const Icon(Icons.refresh),
                              label: const Text('Retry Connection'),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 18),
                    const Wrap(
                      alignment: WrapAlignment.center,
                      spacing: 12,
                      runSpacing: 12,
                      children: [
                        _StatusChip(label: 'AI provider', icon: Icons.psychology),
                        _StatusChip(label: 'Voice', icon: Icons.mic_none),
                        _StatusChip(label: 'English', icon: Icons.language),
                        _StatusChip(label: 'हिंदी', icon: Icons.translate),
                        _StatusChip(label: 'मराठी', icon: Icons.translate),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Sidebar extends StatelessWidget {
  const _Sidebar({required this.onChat, required this.onSettings});

  final VoidCallback onChat;
  final VoidCallback onSettings;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 84,
      color: const Color(0xFF0B1220),
      child: SafeArea(
        child: Column(
          children: [
            const SizedBox(height: 16),
            const Icon(Icons.blur_circular, color: Color(0xFF22D3EE), size: 42),
            const SizedBox(height: 24),
            IconButton(
              tooltip: 'Home',
              onPressed: () {},
              icon: const Icon(Icons.dashboard_outlined),
            ),
            IconButton(
              tooltip: 'AI Chat',
              onPressed: onChat,
              icon: const Icon(Icons.chat_bubble_outline),
            ),
            const IconButton(
              tooltip: 'Voice Assistant',
              onPressed: null,
              icon: Icon(Icons.mic_none),
            ),
            IconButton(
              tooltip: 'Settings',
              onPressed: onSettings,
              icon: const Icon(Icons.settings_outlined),
            ),
            const IconButton(
              tooltip: 'System Status',
              onPressed: null,
              icon: Icon(Icons.monitor_heart_outlined),
            ),
          ],
        ),
      ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({required this.label, required this.icon});

  final String label;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return Chip(
      avatar: Icon(icon, size: 18, color: const Color(0xFF22D3EE)),
      label: Text(label),
      backgroundColor: const Color(0xFF10243A),
      side: const BorderSide(color: Color(0xFF164E63)),
    );
  }
}
