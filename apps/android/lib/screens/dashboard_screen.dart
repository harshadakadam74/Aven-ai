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

  void _openChat() {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ChatScreen(controller: widget.controller),
      ),
    );
  }

  Color get _statusColor => switch (_status) {
        BackendStatus.connected => const Color(0xFF4ADE80),
        BackendStatus.connecting => const Color(0xFFFACC15),
        BackendStatus.unavailable => const Color(0xFFFB7185),
      };

  String get _statusLabel => switch (_status) {
        BackendStatus.connected => 'CONNECTED',
        BackendStatus.connecting => 'CONNECTING',
        BackendStatus.unavailable => 'OFFLINE',
      };

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: DecoratedBox(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
                Color(0xFF0B1725),
                Color(0xFF070B14),
                Color(0xFF080D19),
              ],
            ),
          ),
          child: CustomScrollView(
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
                sliver: SliverList(
                  delegate: SliverChildListDelegate([
                    _buildHeader(),
                    const SizedBox(height: 28),
                    _buildWelcome(),
                    const SizedBox(height: 18),
                    _buildHero(),
                    const SizedBox(height: 22),
                    _buildConnectionCard(),
                    const SizedBox(height: 24),
                    _buildSectionTitle('QUICK ACTIONS', 'Your Aven workspace'),
                    const SizedBox(height: 12),
                    _buildQuickActions(),
                    const SizedBox(height: 22),
                    _buildSectionTitle('CAPABILITIES', 'Available on this device'),
                    const SizedBox(height: 12),
                    _buildCapabilityCard(),
                  ]),
                ),
              ),
            ],
          ),
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: 0,
        backgroundColor: const Color(0xFF0A111F),
        indicatorColor: const Color(0xFF123546),
        onDestinationSelected: (index) {
          if (index == 1) _openChat();
          if (index == 2) _openSettings();
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard),
            label: 'Home',
            tooltip: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.chat_bubble_outline),
            selectedIcon: Icon(Icons.chat_bubble),
            label: 'AI Console',
            tooltip: 'AI Console',
          ),
          NavigationDestination(
            icon: Icon(Icons.tune),
            selectedIcon: Icon(Icons.tune),
            label: 'Settings',
            tooltip: 'Settings',
          ),
        ],
      ),
    );
  }

  Widget _buildHeader() {
    return Row(
      children: [
        Container(
          width: 44,
          height: 44,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: const Color(0xFF103344),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: const Color(0xFF1E7184)),
          ),
          child: const Text(
            'A',
            style: TextStyle(
              color: Color(0xFF67E8F9),
              fontSize: 22,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
        const SizedBox(width: 12),
        const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'AVEN AI',
              style: TextStyle(
                color: Color(0xFFE8F2FF),
                fontSize: 16,
                fontWeight: FontWeight.w800,
                letterSpacing: 1.4,
              ),
            ),
            SizedBox(height: 2),
            Text(
              'PERSONAL INTELLIGENCE',
              style: TextStyle(
                color: Color(0xFF6AC9D8),
                fontSize: 9,
                fontWeight: FontWeight.w700,
                letterSpacing: 1.1,
              ),
            ),
          ],
        ),
        const Spacer(),
        IconButton(
          tooltip: 'Settings',
          onPressed: _openSettings,
          icon: const Icon(Icons.settings_outlined),
          style: IconButton.styleFrom(
            backgroundColor: const Color(0xFF101A29),
            foregroundColor: const Color(0xFFB8C7D9),
          ),
        ),
      ],
    );
  }

  Widget _buildWelcome() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'CONTROL DECK  /  01',
          style: TextStyle(
            color: Color(0xFF56CDE3),
            fontSize: 10,
            fontWeight: FontWeight.w800,
            letterSpacing: 1.5,
          ),
        ),
        const SizedBox(height: 7),
        Text(
          'Welcome to Aven',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                color: const Color(0xFFF3F8FF),
                fontWeight: FontWeight.w700,
              ),
        ),
        const SizedBox(height: 4),
        const Text(
          'Your personal AI workspace, connected to your server.',
          style: TextStyle(color: Color(0xFF91A2B8), height: 1.4),
        ),
      ],
    );
  }

  Widget _buildHero() {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(20, 18, 20, 20),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFF10283A), Color(0xFF0C1726), Color(0xFF0B1220)],
        ),
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: const Color(0xFF174259)),
        boxShadow: const [
          BoxShadow(
            color: Color(0x2217B9D1),
            blurRadius: 28,
            offset: Offset(0, 10),
          ),
        ],
      ),
      child: Column(
        children: [
          Row(
            children: [
              const Text(
                'AVEN CORE',
                style: TextStyle(
                  color: Color(0xFF56CDE3),
                  fontSize: 10,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 1.6,
                ),
              ),
              const Spacer(),
              _StatusPill(label: _statusLabel, color: _statusColor),
            ],
          ),
          const SizedBox(height: 8),
          const AvenOrb(state: AvenState.idle, size: 172),
          const Text(
            'A smarter way to get things done.',
            textAlign: TextAlign.center,
            style: TextStyle(
              color: Color(0xFFF0F8FF),
              fontSize: 20,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 6),
          const Text(
            'Chat with Aven, manage reminders, and reach your desktop assistant.',
            textAlign: TextAlign.center,
            style: TextStyle(color: Color(0xFF9BAEC3), height: 1.4),
          ),
          const SizedBox(height: 18),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: _openChat,
              icon: const Icon(Icons.auto_awesome),
              label: const Text('Open AI Console'),
              style: FilledButton.styleFrom(
                backgroundColor: const Color(0xFF17B9D1),
                foregroundColor: const Color(0xFF04121A),
                padding: const EdgeInsets.symmetric(vertical: 14),
                textStyle: const TextStyle(fontWeight: FontWeight.w700),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildConnectionCard() {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF0C1422),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFF1B2B42)),
      ),
      child: Row(
        children: [
          Container(
            width: 10,
            height: 10,
            decoration: BoxDecoration(
              color: _statusColor,
              shape: BoxShape.circle,
              boxShadow: [
                BoxShadow(
                  color: Color.fromRGBO(
                    _statusColor.red,
                    _statusColor.green,
                    _statusColor.blue,
                    0.35,
                  ),
                  blurRadius: 10,
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'BACKEND CONNECTION',
                  style: TextStyle(
                    color: Color(0xFF56CDE3),
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 1.2,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  _statusMessage,
                  style: const TextStyle(
                    color: Color(0xFFDCE8F5),
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
          ),
          IconButton(
            tooltip: 'Retry connection',
            onPressed: _status == BackendStatus.connecting ? null : _checkBackend,
            icon: const Icon(Icons.refresh),
            color: const Color(0xFF67E8F9),
          ),
        ],
      ),
    );
  }

  Widget _buildSectionTitle(String eyebrow, String title) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          eyebrow,
          style: const TextStyle(
            color: Color(0xFF56CDE3),
            fontSize: 10,
            fontWeight: FontWeight.w800,
            letterSpacing: 1.5,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          title,
          style: const TextStyle(
            color: Color(0xFFE8F2FF),
            fontSize: 16,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }

  Widget _buildQuickActions() {
    return Row(
      children: [
        Expanded(
          child: _ActionCard(
            icon: Icons.chat_bubble_outline,
            title: 'AI Console',
            subtitle: 'Continue your conversation',
            onTap: _openChat,
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _ActionCard(
            icon: Icons.sync,
            title: 'Server status',
            subtitle: 'Check the connection',
            onTap: _status == BackendStatus.connecting ? null : _checkBackend,
          ),
        ),
      ],
    );
  }

  Widget _buildCapabilityCard() {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF0C1422),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFF1B2B42)),
      ),
      child: const Column(
        children: [
          _CapabilityRow(
            icon: Icons.translate,
            title: 'English  ·  हिंदी  ·  मराठी',
            subtitle: 'Multilingual assistant responses',
            color: Color(0xFF67E8F9),
          ),
          Divider(height: 24, color: Color(0xFF1B2B42)),
          _CapabilityRow(
            icon: Icons.mic_off_outlined,
            title: 'Android voice input',
            subtitle: 'Not available on this app yet',
            color: Color(0xFF8494AA),
          ),
        ],
      ),
    );
  }
}

class _ActionCard extends StatelessWidget {
  const _ActionCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: const Color(0xFF0C1422),
      borderRadius: BorderRadius.circular(18),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(18),
        child: Container(
          constraints: const BoxConstraints(minHeight: 112),
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: const Color(0xFF1B2B42)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, color: const Color(0xFF67E8F9), size: 20),
              const SizedBox(height: 10),
              Text(
                title,
                style: const TextStyle(
                  color: Color(0xFFE8F2FF),
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 3),
              Text(
                subtitle,
                style: const TextStyle(
                  color: Color(0xFF8494AA),
                  fontSize: 11,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StatusPill extends StatelessWidget {
  const _StatusPill({required this.label, required this.color});

  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: Color.fromRGBO(color.red, color.green, color.blue, 0.1),
        borderRadius: BorderRadius.circular(30),
        border: Border.all(
          color: Color.fromRGBO(color.red, color.green, color.blue, 0.35),
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 6,
            height: 6,
            decoration: BoxDecoration(color: color, shape: BoxShape.circle),
          ),
          const SizedBox(width: 6),
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 9,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.8,
            ),
          ),
        ],
      ),
    );
  }
}

class _CapabilityRow extends StatelessWidget {
  const _CapabilityRow({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.color,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(icon, color: color, size: 20),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: const TextStyle(
                  color: Color(0xFFE8F2FF),
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 3),
              Text(
                subtitle,
                style: const TextStyle(
                  color: Color(0xFF8494AA),
                  fontSize: 11,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}