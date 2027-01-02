import 'dart:async';
import 'dart:convert';
import 'dart:io';

typedef Json = Map<String, dynamic>;
const maxResponse = 1024 * 1024;
final _uuid = RegExp(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', caseSensitive: false);
bool validId(Object? value) => value is String && _uuid.hasMatch(value);
Json object(Object? value) {
  if (value is! Map<String, dynamic>) throw const FormatException('Invalid object');
  return value;
}
String field(Json row, String name, [int max = 65536]) {
  final value = row[name];
  if (value is! String || value.trim().isEmpty || value.length > max) {
    throw const FormatException('Invalid field');
  }
  return value;
}
List<Json> rows(Object? value, [int max = 100]) {
  if (value is! List || value.length > max) throw const FormatException('Invalid list');
  return value.map(object).toList(growable: false);
}

Uri validateOrigin(String text) {
  final uri = Uri.tryParse(text.trim());
  if (uri == null || !uri.hasAuthority || uri.host.isEmpty ||
      uri.userInfo.isNotEmpty || uri.hasQuery || uri.hasFragment ||
      (uri.path.isNotEmpty && uri.path != '/') ||
      !(uri.scheme == 'https' || (uri.scheme == 'http' && uri.host == '127.0.0.1'))) {
    throw const FormatException('HTTPS or USB loopback only');
  }
  if (uri.port < 1 || uri.port > 65535) throw const FormatException('Invalid port');
  return uri.replace(path: '');
}
class ApiFailure implements Exception {
  final int status;
  const ApiFailure(this.status);
}
class ChatReply {
  final String id, text;
  final List<String> sources;
  const ChatReply(this.id, this.text, this.sources);
}

/// Metadata is displayed only after backend validation and local structural checks.
List<String> citations(Json data, String answer) {
  final status = data['rag_status'];
  if (!['cited','no_references','insufficient_context'].contains(status)) {
    throw const FormatException('Invalid RAG status');
  }
  final items = rows(data['citations'],20);
  if ((status == 'cited') != items.isNotEmpty) throw const FormatException('Missing citations');
  final labels = <String>{};
  final result = <String>[];
  final digest = RegExp(r'^[a-f0-9]{64}$');
  for (final item in items) {
    final label = field(item,'label',4);
    final source = field(item,'source',512);
    final start = item['start'], end = item['end'];
    if (!RegExp(r'^S[1-9][0-9]{0,2}$').hasMatch(label) || !labels.add(label) ||
        !digest.hasMatch(field(item,'document_id',64)) ||
        !digest.hasMatch(field(item,'chunk_id',64)) ||
        source.contains(':') || source.contains('\\') ||
        source.split('/').any((p) => p.isEmpty || p == '..') ||
        source.runes.any((r) => r < 32 || r == 127) ||
        start is! int || end is! int || start < 0 || end <= start || end - start > 4096) {
      throw const FormatException('Invalid citation');
    }
    result.add('[$label] $source');
  }
  final markers = RegExp(r'\[(S[1-9][0-9]*)\]').allMatches(answer).map((m)=>m.group(1)!).toSet();
  if (markers.length != labels.length || !labels.containsAll(markers)) {
    throw const FormatException('Citation mismatch');
  }
  return result;
}

/// No response is committed to UI history until a valid done event.
Future<ChatReply> readChatStream(Stream<List<int>> bytes, String id, bool rag, void Function(String) onText) async {
  if (!validId(id)) throw const FormatException('Invalid ID');
  var total = 0;
  final bounded = bytes.map((part) {
    total += part.length;
    if (total > maxResponse) throw const FormatException('Response limit');
    return part;
  });
  var event = '';
  var reply = '';
  List<String>? sources;
  final data = <String>[];
  await for (final line in bounded.transform(utf8.decoder).transform(const LineSplitter())) {
    if (line.isEmpty) {
      final name = event;
      event = '';
      if (data.isEmpty) continue;
      final value = object(jsonDecode(data.join('\n')));
      data.clear();
      if (name == 'error') throw const ApiFailure(502);
      if (name == 'delta') {
        if (sources != null || value['text'] is! String ||
            (rag ? value['provisional'] != true : value['provisional'] == true)) {
          throw const FormatException('Invalid delta');
        }
        reply += value['text'] as String;
        if (!rag) onText(reply);
      } else if (name == 'citations') {
        if (!rag || sources != null || reply.trim().isEmpty) throw const FormatException('Unexpected citations');
        sources = citations(value, reply);
      } else if (name == 'done') {
        if (value['conversation_id'] != id || reply.trim().isEmpty || (rag && sources == null)) {
          throw const FormatException('Invalid completion');
        }
        return ChatReply(id, reply, sources ?? const []);
      } else {
        throw const FormatException('Unexpected event');
      }
    } else if (line.startsWith('event:')) {
      event = line.substring(6).trim();
    } else if (line.startsWith('data:')) {
      final body = line.substring(5);
      data.add(body.startsWith(' ') ? body.substring(1) : body);
    } else if (!line.startsWith(':')) {
      throw const FormatException('Unknown SSE field');
    }
  }
  throw const FormatException('Incomplete stream');
}

class AqlApi {
  final Uri origin;
  final String _key;
  final HttpClient _http = HttpClient();
  bool _closed = false;
  AqlApi(String endpoint, String key): origin=validateOrigin(endpoint), _key=key.trim() {
    if (_key.isEmpty || _key.length > 512 || _key.runes.any((r)=>r<=32||r>=127)) {
      _http.close(force:true);
      throw const FormatException('Invalid key');
    }
    _http.connectionTimeout = const Duration(seconds: 10);
    _http.findProxy = (_) => 'DIRECT';
  }
  AqlApi fresh() => AqlApi(origin.toString(), _key);
  void close() { _closed=true; _http.close(force:true); }

  Future<HttpClientResponse> _request(String path, {Json? body, bool stream=false, bool authenticated=true}) async {
    if (_closed) throw const ApiFailure(0);
    final uri = origin.resolve(path);
    if (uri.origin != origin.origin) throw const FormatException('Origin mismatch');
    final request = await _http.openUrl(body == null ? 'GET':'POST',uri).timeout(const Duration(seconds:10));
    request.followRedirects = false;
    request.headers.set(HttpHeaders.acceptHeader, stream ? 'text/event-stream' : 'application/json');
    request.headers.set(HttpHeaders.cacheControlHeader, 'no-store');
    if (authenticated) request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $_key');
    if (body != null) {
      request.headers.contentType = ContentType.json;
      request.write(jsonEncode(body));
    }
    final response = await request.close().timeout(const Duration(seconds:120));
    if (response.statusCode < 200 || response.statusCode >= 300) {
      request.abort();
      throw ApiFailure(response.statusCode);
    }
    final type = response.headers.contentType?.mimeType;
    if (type != (stream ? 'text/event-stream' : 'application/json')) {
      request.abort();
      throw const FormatException('Unexpected content type');
    }
    return response;
  }
  Future<Object?> _json(String path,{Json? body,bool authenticated=true}) async {
    final response = await _request(path,body:body,authenticated:authenticated);
    final data = <int>[];
    await for (final chunk in response.timeout(const Duration(seconds:20))) {
      if (data.length+chunk.length>maxResponse) throw const FormatException('Response limit');
      data.addAll(chunk);
    }
    return jsonDecode(utf8.decode(data));
  }
  Future<bool> ready() async => object(await _json('/ready',authenticated:false))['status']=='ready';
  Future<void> verify() async {
    final data = object(await _json('/api/v1/knowledge/stats'));
    for(final key in ['documents','chunks','embeddings']){
      if(data[key] is! int || (data[key] as int)<0) throw const FormatException('Invalid stats');
    }
  }
  Future<String> create() async {
    final data=object(await _json('/api/v1/conversations',body:{}));
    if(!validId(data['conversation_id']) || rows(data['messages']).isNotEmpty) throw const FormatException('Invalid conversation');
    return data['conversation_id'] as String;
  }
  Future<List<Json>> history() async {
    final data=object(await _json('/api/v1/conversations?limit=50&offset=0'));
    final items=rows(data['items'],50);
    for(final row in items){if(!validId(row['conversation_id'])) throw const FormatException('Invalid ID');field(row,'title',512);}
    return items;
  }
  Future<List<Json>> conversation(String id) async {
    if(!validId(id)) throw const FormatException('Invalid ID');
    final data=object(await _json('/api/v1/conversations/$id'));
    if(data['conversation_id']!=id) throw const FormatException('Conversation mismatch');
    final result=<Json>[];
    for(final row in rows(data['messages'],1000)){
      if(row['role']=='system') continue;
      if(!['user','assistant'].contains(row['role'])) throw const FormatException('Invalid role');
      final text=field(row,'content');
      final hasRag=row['rag_status']!=null || row['citations']!=null;
      if(hasRag && row['role']!='assistant') throw const FormatException('Unexpected citations');
      result.add({'role':row['role'],'content':text,'sources':hasRag?citations(row,text):<String>[]});
    }
    return result;
  }
  Future<ChatReply> chat(String id,String message,{required bool rag,required bool memory,required void Function(String) onText}) async {
    if(!validId(id) || message.trim().isEmpty || message.runes.length>(rag?2000:4000) || (rag&&memory)) throw const FormatException('Invalid chat');
    final response=await _request('/api/v1/chat/stream',stream:true,body:{
      'message':message,'conversation_id':id,'mode':'local','allow_cloud':false,
      'use_rag':rag,'use_memory':memory,'data_classification':'unknown',
    });
    if(response.headers.value('x-aql-location')!='local') throw const FormatException('Unexpected inference location');
    return readChatStream(response.timeout(const Duration(seconds:90)),id,rag,onText);
  }
  Future<List<Json>> memories() async => rows(await _json('/api/v1/memories?limit=100'));
  Future<List<Json>> documents() async => rows(await _json('/api/v1/knowledge/documents?limit=50&offset=0'),50);
  Future<Json> system() async => object(await _json('/api/v1/system/status'));
  Future<Json> agent(String goal,String tool) async {
    if(!['add_numbers','network_info'].contains(tool) || goal.trim().isEmpty || goal.runes.length>4000) throw const FormatException('Invalid agent');
    return object(await _json('/api/v1/agents/run',body:{'goal':goal,'required_tool':tool,'max_steps':2,'use_memory':false,'use_rag':false}));
  }
}
