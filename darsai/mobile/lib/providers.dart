import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'api.dart';
import 'models.dart';
import 'store.dart';

final apiProvider = Provider<Api>((ref) {
  final api = Api();
  ref.onDispose(api.client.close);
  return api;
});
final storeProvider = Provider<LocalStore>((ref) => LocalStore());
final darkProvider = StateProvider<bool>((ref) => false);
final booksProvider = FutureProvider<List<Book>>((ref) async {
  Map<String, dynamic> data;
  try {
    data = await ref.read(apiProvider).request('/v1/books', public: true);
  } catch (_) {
    // Only provenance metadata is bundled; never fabricate textbook contents.
    data = jsonDecode(await rootBundle.loadString('assets/textbook_sources.json')) as Map<String, dynamic>;
  }
  return (data['books'] as List).map((j) => Book.fromJson(j as Map<String, dynamic>)).toList();
});
final historyProvider = FutureProvider.family<List<Entry>, bool>((ref, saved) => ref.watch(storeProvider).history(saved: saved));
final progressProvider = FutureProvider<List<Map<String, Object?>>>((ref) => ref.watch(storeProvider).progress());
