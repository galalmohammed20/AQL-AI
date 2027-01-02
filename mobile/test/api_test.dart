import 'dart:convert';
import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:ai/api.dart';

const id='12345678-1234-1234-1234-123456789abc';
String event(String name,Map<String,Object?> data)=>'event: $name\ndata: ${jsonEncode(data)}\n\n';
Stream<List<int>> chunks(String value) async* {
  for(final byte in utf8.encode(value)) {yield [byte];}
}
void main(){
  test('only trusted HTTPS or exact IPv4 USB loopback',(){
    expect(validateOrigin('http://127.0.0.1:8000').host,'127.0.0.1');
    expect(validateOrigin('https://aql.example').scheme,'https');
    for(final value in ['http://192.168.1.2:8000','http://localhost:8000','http://127.0.0.2:8000','https://user@example.com','https://example.com/path','https://example.com/?key=x','https://example.com/#secret','file:///tmp/key']){
      expect(()=>validateOrigin(value),throwsFormatException);
    }
  });
  test('fragmented Unicode SSE commits only after done',() async {
    final delta=event('delta',{'text':'مرحبا 🙂'});
    final done=event('done',{'conversation_id':id});
    final seen=<String>[];
    final result=await readChatStream(chunks((delta+done).replaceAll('\n','\r\n')),id,false,seen.add);
    expect(result.text,'مرحبا 🙂');expect(seen,['مرحبا 🙂']);
  });
  test('missing done and wrong ID are rejected',() async {
    final delta=event('delta',{'text':'test'});
    await expectLater(readChatStream(chunks(delta),id,false,(_){}),throwsFormatException);
    await expectLater(readChatStream(chunks(delta+event('done',{'conversation_id':'other'})),id,false,(_){}),throwsFormatException);
  });
  test('RAG never displays provisional data before valid final citations',() async {
    final seen=<String>[];
    final delta=event('delta',{'text':'Code: X [S1]','provisional':true});
    final source={'label':'S1','source':'notes.txt','document_id':List.filled(64,'a').join(),'chunk_id':List.filled(64,'b').join(),'start':0,'end':9};
    final meta=event('citations',{'rag_status':'cited','citations':[source]});
    final done=event('done',{'conversation_id':id});
    final response=await readChatStream(chunks(delta+meta+done),id,true,seen.add);
    expect(seen,isEmpty);expect(response.sources,['[S1] notes.txt']);
    await expectLater(readChatStream(chunks(delta+done),id,true,seen.add),throwsFormatException);
    await expectLater(readChatStream(chunks(delta+meta+done),id,false,seen.add),throwsFormatException);
    expect(seen,isEmpty);
    expect(()=>citations({'rag_status':'cited','citations':[source]},'X [S2]'),throwsFormatException);
  });
  test('stream failure rejects completion',() async {
    await expectLater(readChatStream(chunks(event('error',{'code':'stream_failed'})),id,false,(_){}),throwsA(isA<ApiFailure>()));
  });
  test('HTTP transport: no bearer on ready, bearer on private calls, no redirects, local SSE',() async {
    final server=await HttpServer.bind(InternetAddress.loopbackIPv4,0);
    var redirectTouched=false;
    final client=AqlApi('http://127.0.0.1:${server.port}','synthetic-key');
    server.listen((request) async {
      final response=request.response;
      response.headers.contentType=ContentType.json;
      if(request.uri.path=='/ready'){
        expect(request.headers.value('authorization'),isNull);
        response.write('{"status":"ready"}');
      }else if(request.uri.path=='/api/v1/knowledge/stats'){
        expect(request.headers.value('authorization'),'Bearer synthetic-key');
        response.write('{"documents":0,"chunks":0,"embeddings":0}');
      }else if(request.uri.path=='/api/v1/conversations'){
        expect(request.method,'POST');
        response.write(jsonEncode({'conversation_id':id,'messages':[]}));
      }else if(request.uri.path=='/api/v1/chat/stream'){
        expect(request.headers.value('authorization'),'Bearer synthetic-key');
        final body=object(jsonDecode(await utf8.decoder.bind(request).join()));
        expect(body['mode'],'local');expect(body['allow_cloud'],false);
        response.headers.contentType=ContentType('text','event-stream');
        response.headers.set('x-aql-location','local');
        response.write(event('delta',{'text':'OK'})+event('done',{'conversation_id':id}));
      }else if(request.uri.path=='/api/v1/system/status'){
        response.statusCode=302;
        response.headers.set('location','/redirect');
      }else{redirectTouched=true;response.statusCode=500;}
      await response.close();
    });
    addTearDown(() async {client.close();await server.close(force:true);});
    expect(await client.ready(),isTrue);await client.verify();
    expect(await client.create(),id);
    expect((await client.chat(id,'hello',rag:false,memory:false,onText:(_){})).text,'OK');
    await expectLater(client.system(),throwsA(isA<ApiFailure>()));
    expect(redirectTouched,isFalse);
  });
}
