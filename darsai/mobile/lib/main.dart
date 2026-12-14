import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'providers.dart';
import 'screens.dart';

void main() { WidgetsFlutterBinding.ensureInitialized(); runApp(const ProviderScope(child: DarsApp())); }

class DarsApp extends ConsumerWidget {
  const DarsApp({super.key});
  @override Widget build(BuildContext context, WidgetRef ref) {
    ThemeData theme(Brightness brightness) {
      final dark = brightness == Brightness.dark;
      final scheme = ColorScheme.fromSeed(seedColor: const Color(0xFF4F46E5), brightness: brightness,
        primary: const Color(0xFF4F46E5), secondary: const Color(0xFF10B981));
      return ThemeData(useMaterial3: true, colorScheme: scheme,
        fontFamily: 'Vazirmatn', brightness: brightness,
        scaffoldBackgroundColor: dark ? const Color(0xFF101321) : const Color(0xFFF6F7FC),
        appBarTheme: const AppBarTheme(backgroundColor: Colors.transparent, elevation: 0, scrolledUnderElevation: 0),
        inputDecorationTheme: InputDecorationTheme(filled: true, fillColor: scheme.surfaceContainerLow,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(18), borderSide: BorderSide.none)),
        cardTheme: CardThemeData(elevation: 0, margin: EdgeInsets.zero,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24))),
        filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(minimumSize: const Size(48, 52), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)))),
      );
    }
    return MaterialApp(title: 'DarsAI', debugShowCheckedModeBanner: false,
      locale: const Locale('fa'), supportedLocales: const [Locale('fa'), Locale('en')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: theme(Brightness.light), darkTheme: theme(Brightness.dark),
      themeMode: ref.watch(darkProvider) ? ThemeMode.dark : ThemeMode.light,
      home: const HomeScreen());
  }
}
