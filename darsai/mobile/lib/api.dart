import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

const apiBase = String.fromEnvironment('API_BASE_URL');

class ApiError implements Exception {
  final String message;
  const ApiError(this.message);
  @override String toString() => message;
}

class Api {
  final http.Client client;
  final FlutterSecureStorage storage;
  Future<String>? _refreshing;
  Api({http.Client? client, FlutterSecureStorage? storage}) : client = client ?? http.Client(),
    storage = storage ?? const FlutterSecureStorage(aOptions: AndroidOptions(encryptedSharedPreferences: true));
  bool get configured => apiBase.startsWith('https://');
  Future<bool> signedIn() async => (await storage.read(key: 'refresh')) != null;

  Future<void> login(String email, String password, {bool signup = false}) async {
    if (!configured) { throw const ApiError('نشانی سرور و خدمت حساب در این نسخه تنظیم نشده است.'); }
    try {
      final r = await client.post(Uri.parse('$apiBase/v1/auth/${signup ? 'signup' : 'login'}'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'email': email.trim(), 'password': password})).timeout(const Duration(seconds: 20));
      final j = _decode(r);
      if (j['access_token'] == null) { throw const ApiError('ورود انجام نشد؛ دوباره کوشش کنید.'); }
      await _session(j);
    } on SocketException { throw const ApiError('اتصال انترنت موجود نیست.'); }
      on TimeoutException { throw const ApiError('زمان اتصال پایان یافت.'); }
  }

  Future<void> _session(Map<String, dynamic> j) async {
    await storage.write(key: 'access', value: j['access_token'] as String);
    await storage.write(key: 'refresh', value: j['refresh_token'] as String);
    await storage.write(key: 'expires', value: (DateTime.now().millisecondsSinceEpoch + ((j['expires_in'] as num?)?.toInt() ?? 3600) * 1000).toString());
  }
  Future<String> token() async {
    final access = await storage.read(key: 'access');
    final expires = int.tryParse(await storage.read(key: 'expires') ?? '0') ?? 0;
    if (access != null && expires > DateTime.now().millisecondsSinceEpoch + 60000) { return access; }
    return _refreshing ??= _refresh().whenComplete(() => _refreshing = null);
  }
  Future<String> _refresh() async {
    final refresh = await storage.read(key: 'refresh');
    if (refresh == null) { throw const ApiError('برای استفاده از آموزگار، نخست وارد حساب شوید.'); }
    final r = await client.post(Uri.parse('$apiBase/v1/auth/refresh'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'refresh_token': refresh})).timeout(const Duration(seconds: 15));
    if (r.statusCode == 400 || r.statusCode == 401) { await storage.deleteAll(); }
    final j = _decode(r);
    await _session(j);
    return j['access_token'] as String;
  }

  Map<String, dynamic> _decode(http.Response r) {
    if (r.statusCode < 200 || r.statusCode >= 300) {
      if (r.statusCode == 429) { throw const ApiError('حد استفاده تکمیل شده؛ لطفاً بعداً کوشش کنید.'); }
      if (r.statusCode == 401) { throw const ApiError('لطفاً دوباره وارد حساب شوید.'); }
      try {
        final j = jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
        if (j['detail'] is String) { throw ApiError(j['detail'] as String); }
      } on FormatException { /* Generic safe error below. */ }
      throw const ApiError('درخواست انجام نشد. اتصال و تنظیمات حساب را بررسی کنید.');
    }
    if (r.bodyBytes.isEmpty) { return {}; }
    return jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> request(String path, {Map<String, dynamic>? body, bool public = false, bool delete = false}) async {
    if (!apiBase.startsWith('https://')) { throw const ApiError('نشانی امن سرور تنظیم نشده است.'); }
    try {
      final headers = {'Content-Type': 'application/json', if (!public) 'Authorization': 'Bearer ${await token()}'};
      final uri = Uri.parse('$apiBase$path');
      final future = delete ? client.delete(uri, headers: headers) : body == null ? client.get(uri, headers: headers) : client.post(uri, headers: headers, body: jsonEncode(body));
      return _decode(await future.timeout(const Duration(seconds: 65)));
    } on SocketException { throw const ApiError('اتصال انترنت موجود نیست؛ کتاب‌های دریافت‌شده آفلاین قابل خواندن اند.'); }
      on TimeoutException { throw const ApiError('زمان درخواست پایان یافت؛ دوباره کوشش کنید.'); }
      on http.ClientException { throw const ApiError('ارتباط با سرور برقرار نشد.'); }
  }

  Future<void> logout() async {
    try {
      final access = await storage.read(key: 'access');
      if (access != null && configured) {
        await client.post(Uri.parse('$apiBase/v1/auth/logout'), headers: {'Authorization': 'Bearer $access'}).timeout(const Duration(seconds: 10));
      }
    } finally { await storage.deleteAll(); }
  }
}
