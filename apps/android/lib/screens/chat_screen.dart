import 'package:flutter/material.dart';

import '../models/chat_message.dart';
import '../state/chat_controller.dart';
import '../widgets/orb.dart';
import 'settings_screen.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key, required this.controller});

  final ChatController controller;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final text = _input.text;
    if (text.trim().isEmpty) return;
    _input.clear();
    await widget.controller.send(text);
    if (_scroll.hasClients) {
      _scroll.animateTo(
        _scroll.position.maxScrollExtent + 120,
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOut,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    return ListenableBuilder(
      listenable: c,
      builder: (context, _) {
        return Scaffold(
          appBar: AppBar(
            title: const Row(
              children: [
                Icon(Icons.blur_circular, color: Color(0xFF67E8F9)),
                SizedBox(width: 10),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Aven AI',
                      style: TextStyle(fontWeight: FontWeight.w700),
                    ),
                    Text(
                      'PERSONAL AI CONSOLE',
                      style: TextStyle(
                        color: Color(0xFF6AC9D8),
                        fontSize: 9,
                        letterSpacing: 1,
                      ),
                    ),
                  ],
                ),
              ],
            ),
            actions: [
              IconButton(
                tooltip: 'New chat',
                icon: const Icon(Icons.add_comment_outlined),
                onPressed: () {
                  c.newConversation();
                  if (_scroll.hasClients) _scroll.jumpTo(0);
                },
              ),
              IconButton(
                tooltip: 'Settings',
                icon: const Icon(Icons.settings_outlined),
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => const SettingsScreen()),
                ),
              ),
            ],
          ),
          body: SafeArea(
            child: Column(
              children: [
                Container(
                  margin: const EdgeInsets.fromLTRB(16, 8, 16, 4),
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                  decoration: BoxDecoration(
                    color: const Color(0xFF0C1422),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: const Color(0xFF1B2B42)),
                  ),
                  child: Row(
                    children: [
                      AvenOrb(state: c.state, size: 66),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'AVEN CORE',
                              style: TextStyle(
                                color: Color(0xFF56CDE3),
                                fontSize: 9,
                                fontWeight: FontWeight.w800,
                                letterSpacing: 1.3,
                              ),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              switch (c.state) {
                                AvenState.idle => 'Ready for your message',
                                AvenState.thinking => 'Working on your request…',
                                AvenState.error => 'Could not complete the request',
                              },
                              style: const TextStyle(
                                color: Color(0xFFE1EDF9),
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                Expanded(
                  child: ListView.builder(
                    controller: _scroll,
                    padding: const EdgeInsets.all(16),
                    itemCount: c.messages.length,
                    itemBuilder: (_, i) => _Bubble(message: c.messages[i]),
                  ),
                ),
                if (c.lastFailedText != null)
                  TextButton.icon(
                    onPressed: c.retry,
                    icon: const Icon(Icons.refresh),
                    label: const Text('Retry last message'),
                  ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
                  child: Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: const Color(0xFF0C1422),
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: const Color(0xFF1B2B42)),
                    ),
                    child: Row(
                      children: [
                        const IconButton(
                          tooltip: 'Android voice input is not available yet',
                          icon: Icon(Icons.mic_off_outlined),
                          onPressed: null,
                        ),
                        Expanded(
                          child: TextField(
                            controller: _input,
                            textInputAction: TextInputAction.send,
                            maxLength: 2000,
                            decoration: const InputDecoration(
                              hintText: 'Message Aven…',
                              counterText: '',
                              border: InputBorder.none,
                            ),
                            onSubmitted: (_) => _send(),
                          ),
                        ),
                        const SizedBox(width: 6),
                        IconButton.filled(
                          tooltip: 'Send',
                          icon: const Icon(Icons.arrow_upward),
                          onPressed: c.busy ? null : _send,
                          style: IconButton.styleFrom(
                            backgroundColor: const Color(0xFF17B9D1),
                            foregroundColor: const Color(0xFF04121A),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.message});

  final ChatMessage message;

  @override
  Widget build(BuildContext context) {
    final isUser = message.sender == Sender.user;
    final scheme = Theme.of(context).colorScheme;
    final background = message.isError
        ? scheme.errorContainer
        : isUser
            ? scheme.primaryContainer
            : scheme.surfaceContainerHighest;
    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 4),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        constraints:
            BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.8),
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(18),
            topRight: const Radius.circular(18),
            bottomLeft: Radius.circular(isUser ? 18 : 5),
            bottomRight: Radius.circular(isUser ? 5 : 18),
          ),
          border: Border.all(
            color: message.isError
                ? Color.fromRGBO(
                    scheme.error.red,
                    scheme.error.green,
                    scheme.error.blue,
                    0.35,
                  )
                : isUser
                    ? const Color(0xFF1D596B)
                    : const Color(0xFF1B2B42),
          ),
        ),
        child: SelectableText(message.text),
      ),
    );
  }
}
