
"""Apply after premium/app_patch.py (V1.2)."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]/'taxispot_ai'
backend=root/'backend/main.py'
mobile=root/'mobile/lib/main.dart'
shutil.copyfile(Path(__file__).with_name('market.py'),backend.parent/'market.py')
s=backend.read_text(encoding='utf-8')
s+='''
from pydantic import BaseModel, Field
from fastapi import Header
from market import overview, add_observation

@app.get('/market')
async def market_endpoint(lat:float=Query(ge=48.2,le=49.5),
    lon:float=Query(ge=1.5,le=3.7),station_id:str|None=None):
    try:
        wx=(await get_insights(lat,lon)).get('weather')
    except Exception: wx=None
    return await overview(lat,lon,wx,station_id)

class TaxiCountReport(BaseModel):
    station_id:str=Field(min_length=1,max_length=100)
    observed_taxis:int=Field(ge=0,le=80)
    reporter_id:str=Field(min_length=8,max_length=80)

@app.post('/market/taxi-observation')
async def market_observation(payload:TaxiCountReport,x_report_key:str=Header(default='')):
    official=await stations()
    return add_observation(payload.station_id,payload.observed_taxis,
        payload.reporter_id,x_report_key,{x['id'] for x in official})
'''
s=s.replace("version='1.2.0'","version='1.3.0'")
backend.write_text(s,encoding='utf-8')

s=mobile.read_text(encoding='utf-8')
def put(anchor,code):
 global s
 if anchor not in s:raise RuntimeError('Missing V1.3 anchor: '+anchor)
 s=s.replace(anchor,code+anchor,1)
put(' Map<String,dynamic>? intel;', '''
 Map<String,dynamic>? marketData; DateTime? lastMarket; bool marketBusy=false;
 final reporterId=DateTime.now().microsecondsSinceEpoch.toString();
''')
put(' Future<void> refresh() async {', '''
 Future<void> loadMarket(Position p) async {
   if(marketBusy||!active)return;
   if(lastMarket!=null && DateTime.now().difference(lastMarket!).inMinutes<3)return;
   marketBusy=true;
   try {
     final endpoint=Uri.parse('$api/market').replace(queryParameters:{
       'lat':'${p.latitude}','lon':'${p.longitude}',
       if(rows.isNotEmpty)'station_id':'${rows.first['id']}',
     });
     final response=await http.get(endpoint).timeout(const Duration(seconds:60));
     if(response.statusCode==200 && mounted && active){
       setState((){marketData=Map<String,dynamic>.from(jsonDecode(response.body) as Map);
         lastMarket=DateTime.now();});
     }
   }catch(_){}finally{marketBusy=false;}
 }
 Future<void> reportCount(dynamic station) async {
   final count=TextEditingController();
   final key=TextEditingController();
   final decision=await showDialog<bool>(context:context,builder:(ctx)=>AlertDialog(
     title:const Text('Signaler les taxis visibles'),
     content:Column(mainAxisSize:MainAxisSize.min,children:[
       Text('${station['name']} — observation volontaire, non vérifiée.'),
       TextField(controller:count,keyboardType:TextInputType.number,
         decoration:const InputDecoration(labelText:'Nombre de taxis visibles')),
       TextField(controller:key,obscureText:true,
         decoration:const InputDecoration(labelText:'Clé de contribution')),
     ]),actions:[TextButton(onPressed:()=>Navigator.pop(ctx,false),
       child:const Text('Annuler')),
       FilledButton(onPressed:()=>Navigator.pop(ctx,true),child:const Text('Envoyer'))]));
   if(decision==true){
     final n=int.tryParse(count.text);
     if(n==null||n<0||n>80){
       if(mounted)ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
         content:Text('Saisir un nombre entre 0 et 80')));
     }else{
       try{
         final res=await http.post(Uri.parse('$api/market/taxi-observation'),
           headers:{'content-type':'application/json','X-Report-Key':key.text},
           body:jsonEncode({'station_id':'${station['id']}',
             'observed_taxis':n,'reporter_id':reporterId}));
         if(res.statusCode!=200)throw Exception('HTTP ${res.statusCode}');
         lastMarket=null;
         if(pos!=null)await loadMarket(pos!);
         if(mounted)ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
           content:Text('Observation reçue (non vérifiée)')));
       }catch(_){if(mounted)ScaffoldMessenger.of(context).showSnackBar(
         const SnackBar(content:Text('Signalement indisponible : vérifiez la clé')));}
     }
   }
   count.dispose();key.dispose();
 }
''')
put(' loadIntel(p);',''' loadMarket(p);
''')
put("           const Text('AÉROPORTS · HORS CLASSEMENT',", '''
           if(marketData!=null) ...[
             Container(padding:const EdgeInsets.all(14),
               decoration:BoxDecoration(color:surface,
                 borderRadius:BorderRadius.circular(20)),
               child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
                 const Row(children:[Icon(Icons.analytics_outlined,color:mint),
                   SizedBox(width:8),Text('INTELLIGENCE MARCHÉ',style:TextStyle(
                     color:mint,fontWeight:FontWeight.w800))]),
                 const SizedBox(height:8),
                 Text('Indice exploratoire : ${marketData!['forecast']['index']}/100',
                   style:const TextStyle(fontSize:19,fontWeight:FontWeight.bold)),
                 const Text('Non entraîné sur des courses réelles',
                   style:TextStyle(fontSize:11,color:soft)),
                 const SizedBox(height:8),
                 for(final name in ['traffic','sncf','rer','airports'])
                   Padding(padding:const EdgeInsets.only(bottom:4),
                     child:Text('${name.toUpperCase()} : '
                       '${marketData![name]['status']}',
                       style:const TextStyle(fontSize:12,color:soft))),
                 if(marketData!['traffic']['data']!=null)
                   Text('Trafic proche : '
                     '${marketData!['traffic']['data']['current_speed_kmh']} km/h',
                     style:const TextStyle(color:mint,fontSize:12)),
                 if(marketData!['sncf']['data']!=null)
                   Text('SNCF : ${marketData!['sncf']['data'].length} gare(s) suivie(s)',
                     style:const TextStyle(color:soft,fontSize:12)),
                 if(marketData!['airports']['data']!=null)
                   for(final airport in marketData!['airports']['data'])
                     Text('Vols ${airport['airport']} : ${airport['flights'].length} réponses',
                       style:const TextStyle(color:soft,fontSize:12)),
                 if(marketData!['taxi_count']!=null)
                   Text('Taxis signalés : '
                     '${marketData!['taxi_count']['observed_taxis_median'] ?? 'inconnu'} '
                     '(${marketData!['taxi_count']['reports']} témoignage(s))',
                     style:const TextStyle(color:soft,fontSize:12)),
                 if(rows.isNotEmpty)
                   TextButton.icon(onPressed:()=>reportCount(rows.first),
                     icon:const Icon(Icons.add_circle_outline),
                     label:const Text('Signaler les taxis visibles')),
                 const Text('Données fournisseurs selon clés configurées. '
                   'Passages RER ≠ voyageurs sortants. Vols ≠ passagers. '
                   'Les signalements ne sont pas un comptage officiel.',
                   style:TextStyle(fontSize:10,color:soft)),
               ])),
             const SizedBox(height:14),
           ],
''')
mobile.write_text(s,encoding='utf-8')
print('Market V1.3 patch applied')
