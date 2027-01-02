import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'api.dart';

void main() => runApp(const AqlApp());

class AqlApp extends StatefulWidget {
  const AqlApp({super.key});
  @override
  State<AqlApp> createState()=>_AqlAppState();
}
class _AqlAppState extends State<AqlApp> {
  bool arabic=false, dark=true;
  ThemeData theme(Brightness brightness) => ThemeData(
    useMaterial3:true, brightness:brightness,
    colorScheme:ColorScheme.fromSeed(seedColor:const Color(0xff168b81),brightness:brightness),
    scaffoldBackgroundColor:brightness==Brightness.dark?const Color(0xff0c1420):const Color(0xfff5f7f8),
    inputDecorationTheme:const InputDecorationTheme(border:OutlineInputBorder(borderRadius:BorderRadius.all(Radius.circular(16)))),
  );
  @override
  Widget build(BuildContext context)=>MaterialApp(
    debugShowCheckedModeBanner:false,title:'AQL AI',
    theme:theme(Brightness.light),darkTheme:theme(Brightness.dark),
    themeMode:dark?ThemeMode.dark:ThemeMode.light,
    locale:Locale(arabic?'ar':'en'),supportedLocales:const [Locale('en'),Locale('ar')],
    localizationsDelegates:GlobalMaterialLocalizations.delegates,
    home:Workspace(arabic:arabic,dark:dark,onLanguage:()=>setState(()=>arabic=!arabic),onTheme:()=>setState(()=>dark=!dark)),
  );
}
class Workspace extends StatefulWidget {
  final bool arabic,dark;
  final VoidCallback onLanguage,onTheme;
  const Workspace({super.key,required this.arabic,required this.dark,required this.onLanguage,required this.onTheme});
  @override
  State<Workspace> createState()=>_WorkspaceState();
}
class _WorkspaceState extends State<Workspace> {
  final endpoint=TextEditingController(text:'http://127.0.0.1:8000');
  final keyInput=TextEditingController();
  final draft=TextEditingController();
  final goal=TextEditingController();
  final scroll=ScrollController();
  AqlApi? api;
  String? conversationId;
  List<Json> messages=[], library=[];
  String partial='',pending='',notice='',agentTool='add_numbers',libraryKind='history';
  Json? agentResult, systemResult;
  bool busy=false, chatBusy=false, needsSync=false, rag=false,memory=false, ready=false;
  int tab=0, generation=0;
  String t(String en,String ar)=>widget.arabic?ar:en;
  bool get connected=>api!=null;
  @override
  void dispose(){
    generation++;api?.close();endpoint.dispose();keyInput.dispose();draft.dispose();goal.dispose();scroll.dispose();super.dispose();
  }
  void follow(){
    WidgetsBinding.instance.addPostFrameCallback((_){
      if(mounted&&scroll.hasClients) scroll.jumpTo(scroll.position.maxScrollExtent);
    });
  }
  String error(Object e) {
    if(e is ApiFailure && [401,403].contains(e.status)) return t('Authentication or policy denied.','رفض المصادقة أو سياسة الأمان.');
    if(e is FormatException) return t('Invalid input or server response.','إدخال أو استجابة غير صالحة.');
    return t('Request failed. Check connection and server.','فشل الطلب. تحقق من الاتصال والخادم.');
  }
  Future<void> connect() async {
    if(busy||connected)return;
    setState((){busy=true;notice='';});
    AqlApi? candidate;
    try {
      final c=AqlApi(endpoint.text,keyInput.text);
      candidate=c;
      await c.verify().timeout(const Duration(seconds:25));
      bool status=false;
      try {status=await c.ready().timeout(const Duration(seconds:12));} catch (_) {}
      if(!mounted){c.close();return;}
      setState((){api=c;ready=status;keyInput.clear();tab=0;});
    } catch(e){candidate?.close();if(mounted)setState(()=>notice=error(e));}
    finally{if(mounted)setState(()=>busy=false);}
  }
  void disconnect(){
    if(busy)return;
    generation++;api?.close();
    setState((){
      api=null;messages=[];library=[];conversationId=null;agentResult=null;systemResult=null;ready=false;
      needsSync=false;rag=false;memory=false;notice='';partial='';pending='';draft.clear();goal.clear();keyInput.clear();
    });
  }
  Future<void> send() async {
    final c=api;
    final text=draft.text.trim();
    if(c==null){setState(()=>tab=3);return;}
    if(busy||needsSync||text.isEmpty||text.runes.length>(rag?2000:4000))return;
    final stamp=++generation;
    setState((){busy=true;chatBusy=true;pending=text;partial='';notice='';});
    follow();
    try{
      final id=conversationId??await c.create().timeout(const Duration(seconds:25));
      if(!mounted||stamp!=generation)return;
      conversationId=id;
      final result=await c.chat(id,text,rag:rag,memory:memory,onText:(value){
        if(mounted&&stamp==generation){setState(()=>partial=value);follow();}
      }).timeout(const Duration(minutes:3));
      if(!mounted||stamp!=generation)return;
      setState((){
        messages.add({'role':'user','content':text,'sources':<String>[]});
        messages.add({'role':'assistant','content':result.text,'sources':result.sources});
        draft.clear();partial='';pending='';
      });
      follow();
    }catch(e){
      if(mounted&&stamp==generation){
        c.close();
        setState((){api=c.fresh();needsSync=conversationId!=null;notice=error(e);pending='';partial='';});
      }
    }finally{if(mounted&&stamp==generation)setState((){busy=false;chatBusy=false;});}
  }
  void stop(){
    final c=api;if(c==null||!chatBusy)return;
    generation++;c.close();
    setState((){
      api=c.fresh();busy=false;chatBusy=false;needsSync=conversationId!=null;pending='';partial='';
      notice=t('Stopped locally. Reload history before retrying.','أوقف الطلب محليًا. استعد السجل قبل إعادة الإرسال.');
    });
  }
  Future<void> restore(String id) async {
    final c=api;if(c==null||busy)return;
    if(draft.text.trim().isNotEmpty&&id!=conversationId){
      final ok=await confirm(t('Discard the current draft?','حذف المسودة الحالية؟'));
      if(!ok||!mounted||busy)return;
    }
    setState((){busy=true;notice='';});
    try{
      final data=await c.conversation(id).timeout(const Duration(seconds:30));
      if(!mounted)return;
      setState((){
        conversationId=id;messages=data;tab=0;needsSync=false;draft.clear();partial='';pending='';
      });follow();
    }catch(e){if(mounted)setState(()=>notice=error(e));}
    finally{if(mounted)setState(()=>busy=false);}
  }
  Future<bool> confirm(String text) async => await showDialog<bool>(context:context,builder:(ctx)=>AlertDialog(
    content:Text(text),actions:[TextButton(onPressed:()=>Navigator.pop(ctx,false),child:Text(t('Cancel','إلغاء'))),
      FilledButton(onPressed:()=>Navigator.pop(ctx,true),child:Text(t('Continue','متابعة')))],
    ))??false;
  Future<void> newChat() async {
    if(busy)return;
    if(draft.text.trim().isNotEmpty||needsSync){
      if(!await confirm(t('Start a new chat? The old conversation remains on the server.','محادثة جديدة؟ سيبقى السجل السابق على الخادم.')))return;
    }
    if(!mounted||busy)return;
    setState((){conversationId=null;messages=[];draft.clear();needsSync=false;notice='';partial='';pending='';rag=false;memory=false;});
  }
  Future<void> loadLibrary(String kind) async {
    final c=api;if(c==null||busy)return;
    setState((){busy=true;libraryKind=kind;library=[];notice='';});
    try{
      final result=await (kind=='history'?c.history():kind=='memory'?c.memories():c.documents()).timeout(const Duration(seconds:30));
      for(final row in result){
        if(kind=='history'){field(row,'title',512);if(!validId(row['conversation_id']))throw const FormatException();}
        else if(kind=='memory'){field(row,'content',8192);field(row,'kind',32);}
        else{field(row,'title',512);field(row,'source',512);}
      }
      if(mounted)setState(()=>library=result);
    }catch(e){if(mounted)setState(()=>notice=error(e));}
    finally{if(mounted)setState(()=>busy=false);}
  }
  Future<void> loadSystem() async {
    final c=api;if(c==null||busy)return;
    setState((){busy=true;notice='';});
    try{
      final result=await c.system().timeout(const Duration(seconds:30));
      bool status=false;
      try{status=await c.ready().timeout(const Duration(seconds:12));}catch(_){}
      if(mounted)setState((){systemResult=result;ready=status;});
    }catch(e){if(mounted)setState(()=>notice=error(e));}
    finally{if(mounted)setState(()=>busy=false);}
  }
  Future<void> runAgent() async {
    final c=api;if(c==null||busy||goal.text.trim().isEmpty)return;
    setState((){busy=true;notice='';agentResult=null;});
    try{
      final result=await c.agent(goal.text.trim(),agentTool).timeout(const Duration(minutes:3));
      if(!['completed','step_limit','failed','denied'].contains(result['status'])||!validId(result['request_id']))throw const FormatException();
      if(mounted)setState(()=>agentResult=result);
    }catch(e){if(mounted)setState(()=>notice=error(e));}
    finally{if(mounted)setState(()=>busy=false);}
  }
  void navigate(int index){
    if(busy)return;
    setState((){tab=index;notice='';});
    if(index==1&&connected)unawaited(loadLibrary(libraryKind));
  }
  Widget connectionPrompt()=>Center(child:Padding(padding:const EdgeInsets.all(24),child:Column(mainAxisSize:MainAxisSize.min,children:[
    Image.asset('assets/aql.png',width:72,height:72),
    const SizedBox(height:16),
    Text(t('Connect to your AQL AI server','اتصل بخادم AQL AI'),style:Theme.of(context).textTheme.titleLarge,textAlign:TextAlign.center),
    const SizedBox(height:8),Text(t('Your assistant runs on your computer.','يعمل مساعدك على جهاز الكمبيوتر.'),textAlign:TextAlign.center),
    const SizedBox(height:20),FilledButton.icon(onPressed:()=>navigate(3),icon:const Icon(Icons.link),label:Text(t('Connection settings','إعدادات الاتصال'))),
  ])));
  Widget bubble(Json row){
    final user=row['role']=='user';
    final text=row['content'] as String;
    final sources=(row['sources'] as List<Object?>?)??const [];
    return Align(alignment:user?AlignmentDirectional.centerEnd:AlignmentDirectional.centerStart,child:ConstrainedBox(
      constraints:const BoxConstraints(maxWidth:680),
      child:Container(margin:const EdgeInsets.only(bottom:14),padding:const EdgeInsets.all(15),
        decoration:BoxDecoration(color:user?Theme.of(context).colorScheme.primaryContainer:Theme.of(context).colorScheme.surfaceContainerLow,
          borderRadius:BorderRadius.circular(18)),
        child:Column(crossAxisAlignment:CrossAxisAlignment.start,mainAxisSize:MainAxisSize.min,children:[
          Row(mainAxisSize:MainAxisSize.min,children:[
            Icon(user?Icons.person_outline:Icons.auto_awesome,size:17),const SizedBox(width:8),
            Text(user?t('You','أنت'):'AQL AI',style:const TextStyle(fontWeight:FontWeight.bold)),
            IconButton(visualDensity:VisualDensity.compact,tooltip:t('Copy','نسخ'),icon:const Icon(Icons.copy,size:17),onPressed:()=>unawaited(Clipboard.setData(ClipboardData(text:text)))),
          ]),
          SelectableText(text,textDirection:RegExp(r'[\u0600-\u06ff]').hasMatch(text)?TextDirection.rtl:TextDirection.ltr),
          for(final source in sources) Padding(padding:const EdgeInsets.only(top:8),child:Text(source.toString(),style:TextStyle(color:Theme.of(context).colorScheme.primary))),
        ]),
      ),
    ));
  }
  Widget chatPage(){
    if(!connected)return connectionPrompt();
    return Column(children:[
      Padding(padding:const EdgeInsets.fromLTRB(16,8,16,4),child:Row(children:[
        Icon(Icons.shield_outlined,size:18,color:Theme.of(context).colorScheme.primary),
        const SizedBox(width:6),Expanded(child:Text(t('Local only · no cloud','محلي فقط · دون سحابة'))),
        TextButton.icon(onPressed:busy?null:()=>unawaited(newChat()),icon:const Icon(Icons.add),label:Text(t('New','جديدة'))),
      ])),
      Expanded(child:messages.isEmpty&&!chatBusy?ListView(padding:const EdgeInsets.all(24),children:[
        Center(child:Image.asset('assets/aql.png',width:72,height:72)),
        const SizedBox(height:14),
        Center(child:Text(t('What shall we work on?','ماذا نعمل اليوم؟'),style:Theme.of(context).textTheme.headlineSmall)),
        const SizedBox(height:20),
        for(final prompt in [t('Explain DNS in three points.','اشرح DNS في ثلاث نقاط.'),t('Compare TCP and UDP.','قارن بين TCP وUDP.'),t('Explain a Python function.','اشرح دالة Python.')])
          Card(child:ListTile(leading:const Icon(Icons.arrow_outward),title:Text(prompt),onTap:busy?null:()=>draft.text=prompt)),
      ]):ListView(controller:scroll,padding:const EdgeInsets.symmetric(horizontal:12,vertical:10),children:[
        for(final row in messages)bubble(row),
        if(pending.isNotEmpty)bubble({'role':'user','content':pending}),
        if(partial.isNotEmpty)bubble({'role':'assistant','content':partial}),
        if(chatBusy)const LinearProgressIndicator(),
      ])),
      if(needsSync)Padding(padding:const EdgeInsets.symmetric(horizontal:16),child:OutlinedButton.icon(
        onPressed:busy?null:()=>unawaited(restore(conversationId!)),icon:const Icon(Icons.sync),label:Text(t('Reload history before retry','استعادة السجل قبل المحاولة')))),
      Padding(padding:const EdgeInsets.fromLTRB(12,4,12,8),child:Column(children:[
        Row(children:[
          FilterChip(label:Text(t('Knowledge','المعرفة')),selected:rag,onSelected:busy?null:(v)=>setState((){rag=v;if(v)memory=false;})),
          const SizedBox(width:8),
          FilterChip(label:Text(t('Memory','الذاكرة')),selected:memory,onSelected:busy?null:(v)=>setState((){memory=v;if(v)rag=false;})),
        ]),
        Row(crossAxisAlignment:CrossAxisAlignment.end,children:[
          Expanded(child:TextField(controller:draft,enabled:!busy,maxLines:5,minLines:1,maxLength:rag?2000:4000,
            decoration:InputDecoration(hintText:t('Write a message','اكتب رسالة'),counterText:''))),
          const SizedBox(width:8),
          FilledButton(onPressed:chatBusy?stop:busy||needsSync?null:()=>unawaited(send()),style:FilledButton.styleFrom(shape:const CircleBorder(),padding:const EdgeInsets.all(16)),
            child:Icon(chatBusy?Icons.stop:Icons.arrow_upward),),
        ]),
      ])),
    ]);
  }
  Widget libraryPage(){
    if(!connected)return connectionPrompt();
    return Column(children:[
      Padding(padding:const EdgeInsets.all(12),child:Wrap(spacing:8,children:[
        for(final entry in [('history',t('Chats','المحادثات')),('memory',t('Memory','الذاكرة')),('knowledge',t('Knowledge','المعرفة'))])
          ChoiceChip(label:Text(entry.$2),selected:libraryKind==entry.$1,onSelected:busy?null:(_)=>unawaited(loadLibrary(entry.$1))),
        IconButton(onPressed:busy?null:()=>unawaited(loadLibrary(libraryKind)),icon:const Icon(Icons.refresh),tooltip:t('Refresh','تحديث')),
      ])),
      if(busy)const LinearProgressIndicator(),
      if(library.isEmpty&&!busy)Padding(padding:const EdgeInsets.all(20),child:Text(t('No records / refresh to load.','لا سجلات / حدّث للتحميل.'))),
      Expanded(child:ListView.builder(padding:const EdgeInsets.all(12),itemCount:library.length,itemBuilder:(context,index){
        final row=library[index];
        return Card(child:ListTile(
          leading:Icon(libraryKind=='history'?Icons.chat_bubble_outline:libraryKind=='memory'?Icons.psychology_outlined:Icons.description_outlined),
          title:Text((libraryKind=='memory'?row['content']:row['title']) as String),
          subtitle:libraryKind=='history'?null:Text((libraryKind=='memory'?row['kind']:row['source']) as String),
          onTap:libraryKind=='history'&&!busy?()=>unawaited(restore(row['conversation_id'] as String)):null,
        ));
      })),
    ]);
  }
  Widget agentPage(){
    if(!connected)return connectionPrompt();
    return ListView(padding:const EdgeInsets.all(20),children:[
      Text(t('Local tools','الأدوات المحلية'),style:Theme.of(context).textTheme.headlineSmall),
      const SizedBox(height:8),Text(t('Only the approved calculator and offline CIDR analysis. No shell or network scans.','الحاسبة وتحليل CIDR دون اتصال فقط. لا أوامر نظام أو مسح شبكات.')),
      const SizedBox(height:20),
      DropdownButtonFormField<String>(initialValue:agentTool,decoration:const InputDecoration(labelText:'Tool'),items:[
        DropdownMenuItem(value:'add_numbers',child:Text(t('Calculator','الحاسبة'))),
        DropdownMenuItem(value:'network_info',child:Text(t('CIDR analysis','تحليل CIDR'))),
      ],onChanged:busy?null:(value)=>setState(()=>agentTool=value!)),
      const SizedBox(height:12),
      TextField(controller:goal,enabled:!busy,maxLength:4000,maxLines:4,decoration:InputDecoration(labelText:t('Task','المهمة'))),
      FilledButton(onPressed:busy?null:()=>unawaited(runAgent()),child:Text(t('Run approved tool','تشغيل الأداة المسموحة'))),
      if(busy)const LinearProgressIndicator(),
      if(agentResult!=null)Card(child:Padding(padding:const EdgeInsets.all(16),child:SelectableText(const JsonEncoder.withIndent('  ').convert(agentResult)))),
    ]);
  }
  Widget settingsPage()=>ListView(padding:const EdgeInsets.all(20),children:[
    Text(t('Connection','الاتصال'),style:Theme.of(context).textTheme.headlineSmall),
    const SizedBox(height:12),
    TextField(controller:endpoint,enabled:!connected&&!busy,keyboardType:TextInputType.url,autocorrect:false,decoration:InputDecoration(labelText:t('Server origin','عنوان الخادم'))),
    const SizedBox(height:12),
    if(!connected)TextField(controller:keyInput,enabled:!busy,obscureText:true,autocorrect:false,enableSuggestions:false,enableIMEPersonalizedLearning:false,decoration:InputDecoration(labelText:t('Backend API key','مفتاح الخادم'))),
    const SizedBox(height:12),
    Text(t('HTTPS with a trusted certificate, or USB forwarding to 127.0.0.1. Key stays in memory until disconnect.','HTTPS بشهادة موثوقة، أو اتصال USB إلى 127.0.0.1. المفتاح في الذاكرة حتى قطع الاتصال.')),
    const SizedBox(height:12),
    FilledButton(onPressed:busy?null:connected?disconnect:()=>unawaited(connect()),child:Text(connected?t('Disconnect','قطع الاتصال'):t('Verify and connect','تحقق واتصل'))),
    if(connected)OutlinedButton.icon(onPressed:busy?null:()=>unawaited(loadSystem()),icon:const Icon(Icons.health_and_safety_outlined),label:Text(t('Check system','فحص النظام'))),
    if(busy)const LinearProgressIndicator(),
    if(systemResult!=null)Card(child:Padding(padding:const EdgeInsets.all(14),child:SelectableText(const JsonEncoder.withIndent('  ').convert(systemResult)))),
    const Divider(height:40),
    SwitchListTile(value:widget.dark,title:Text(t('Dark theme','المظهر الداكن')),onChanged:(_)=>widget.onTheme()),
    SwitchListTile(value:widget.arabic,title:Text(t('Arabic interface','الواجهة العربية')),onChanged:(_)=>widget.onLanguage()),
  ]);
  @override
  Widget build(BuildContext context){
    final pages=[chatPage,libraryPage,agentPage,settingsPage];
    return Scaffold(
      appBar:AppBar(title:Row(children:[
        Image.asset('assets/aql.png',width:34,height:34),const SizedBox(width:10),
        const Text('AQL AI',style:TextStyle(fontWeight:FontWeight.w700)),
      ]),actions:[
        Padding(padding:const EdgeInsetsDirectional.only(end:16),child:Semantics(label:connected?(ready?t('Server ready','الخادم جاهز'):t('Connected; readiness unknown','متصل؛ الجاهزية غير مؤكدة')):t('Not connected','غير متصل'),
          child:Icon(connected?Icons.link:Icons.link_off,color:connected&&ready?Theme.of(context).colorScheme.primary:Theme.of(context).colorScheme.outline))),
      ]),
      body:SafeArea(child:Column(children:[
        if(notice.isNotEmpty)Material(color:Theme.of(context).colorScheme.errorContainer,child:ListTile(dense:true,title:Text(notice),trailing:IconButton(tooltip:t('Dismiss','إغلاق'),onPressed:()=>setState(()=>notice=''),icon:const Icon(Icons.close)))),
        Expanded(child:pages[tab]()),
      ])),
      bottomNavigationBar:NavigationBar(selectedIndex:tab,onDestinationSelected:navigate,destinations:[
        NavigationDestination(icon:const Icon(Icons.chat_bubble_outline),label:t('Chat','المحادثة')),
        NavigationDestination(icon:const Icon(Icons.folder_outlined),label:t('Library','المكتبة')),
        NavigationDestination(icon:const Icon(Icons.hub_outlined),label:t('Agents','الوكلاء')),
        NavigationDestination(icon:const Icon(Icons.settings_outlined),label:t('Settings','الإعدادات')),
      ]),
    );
  }
}
