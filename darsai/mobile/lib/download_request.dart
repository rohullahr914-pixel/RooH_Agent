import 'package:http/http.dart' as http;

http.Request makePdfRequest(String url, String token) => http.Request('GET', Uri.parse(url))..headers['Authorization'] = 'Bearer $token';
