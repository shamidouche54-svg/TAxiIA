
"""V1.5: rail events. Run after V1.4 routing patch."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]/"taxispot_ai"
backend=root/"backend/main.py"
mobile=root/"mobile/lib/main.dart"
shutil.copyfile(Path(__file__).with_name("rail.py"),backend.parent/"rail.py")
s=backend.read_text(encoding="utf-8")
s+='''
from rail import rail_pulse

@app.get('/rail-pulse')
async def rail_pulse_endpoint(lat:float=Query(ge=48.2,le=49.5),
    lon:float=Query(ge=1.5,le=3.7)):
    return await rail_pulse(lat,lon)
'''
s=s.replace("version='1.4.0'","version='1.5.0'")
backend.write_text(s,encoding="utf-8")

s=mobile.read_text(encoding="utf-8")
def inject(anchor,text):
    global s
    if anchor not in s:raise RuntimeError('Missing V1.5 anchor: '+anchor)
    s=s.replace(anchor,text+anchor,1)
inject(" Map<String,dynamic>? marketData;",'''
 Map<String,dynamic>? railData;
 DateTime? lastRail;
 bool railBusy=false;
''')
inject(" Future<void> refresh() async {",'''
 Future<void> loadRail(Position point) async {
   if(railBusy||!active)return;
   if(lastRail!=null && DateTime.now().difference(lastRail!).inMinutes<3)return;
   railBusy=true;
   try {
     final uri=Uri.parse('$api/rail-pulse').replace(queryParameters:{
       'lat':'${point.latitude}','lon':'${point.longitude}',
     });
     final response=await http.get(uri).timeout(const Duration(seconds:35));
     if(response.statusCode==200 && mounted && active) {
       final responseData=Map<String,dynamic>.from(
         jsonDecode(response.body) as Map);
       setState((){railData=responseData;lastRail=DateTime.now();});
     }
   }catch(_) {
     // Existing station guidance continues working if rail providers fail.
   }finally{railBusy=false;}
 }
''')
inject(" loadMarket(p);",''' loadRail(p);
''')
inject("           const Text('AÉROPORTS · HORS CLASSEMENT',",'''
           if(railData!=null) ...[
             Container(
               padding:const EdgeInsets.all(14),
               decoration:BoxDecoration(
                 color:surface,borderRadius:BorderRadius.circular(20)),
               child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
                 const Row(children:[
                   Icon(Icons.train_outlined,color:mint),
                   SizedBox(width:8),
                   Text('RADAR SNCF / RER',style:TextStyle(
                     color:mint,fontWeight:FontWeight.w800)),
                 ]),
                 const SizedBox(height:8),
                 for(final type in ['sncf','rer']) ...[
                   Text('${type.toUpperCase()} · ${railData![type]['status']}',
                     style:const TextStyle(color:soft,fontSize:12)),
                   for(final station in
                       (railData![type]['stations'] as List? ?? []).take(3))
                     if((station['arrivals'] as List? ?? []).isNotEmpty)
                       Padding(padding:const EdgeInsets.only(top:6,bottom:3),
                         child:Column(crossAxisAlignment:CrossAxisAlignment.start,
                           children:[
                             Text('${station['name']}',
                               style:const TextStyle(fontWeight:FontWeight.bold)),
                             for(final event in
                                 (station['arrivals'] as List? ?? []).take(3))
                               Text('• ${event['arrival_local']}  '
                                 '${event['line'] ?? 'Train'}  '
                                 '(${event['minutes_until']} min) '
                                 '· ${event['freshness']}',
                                 style:const TextStyle(fontSize:11,color:soft)),
                           ])),
                 ],
                 const SizedBox(height:8),
                 for(final hot in
                     (railData!['potential_hotspots'] as List? ?? []).take(4))
                   Padding(padding:const EdgeInsets.only(bottom:5),
                     child:Row(children:[
                       const Icon(Icons.trending_up,size:15,color:mint),
                       const SizedBox(width:6),
                       Expanded(child:Text(
                         '${hot['name']} : ${hot['next_25_min']} arrivée(s) '
                         'ou passage(s) dans 25 min',
                         style:const TextStyle(fontSize:11,color:mint))),
                     ])),
                 const Text('Signal d’affluence potentiel, non un comptage '
                   'de voyageurs ni de demandes de taxis. '
                   'Des horaires peuvent être théoriques.',
                   style:TextStyle(color:soft,fontSize:10)),
               ])),
             const SizedBox(height:14),
           ],
''')
mobile.write_text(s,encoding="utf-8")
print("V1.5 rail UI and API added")
