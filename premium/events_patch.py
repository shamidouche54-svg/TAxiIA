
"""V1.6 events radar: apply following SNCF/RER patch."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]/"taxispot_ai"
backend=root/"backend/main.py"
mobile=root/"mobile/lib/main.dart"
shutil.copyfile(Path(__file__).with_name("events.py"),backend.parent/"events.py")
s=backend.read_text(encoding="utf-8")
s+='''
from events import events_radar

@app.get('/paris-events')
async def paris_events_endpoint(
    lat:float=Query(ge=48.2,le=49.5),
    lon:float=Query(ge=1.5,le=3.7)
):
    return await events_radar(lat,lon)
'''
s=s.replace("version='1.5.0'","version='1.6.0'")
backend.write_text(s,encoding="utf-8")

s=mobile.read_text(encoding="utf-8")
def inject(anchor,text):
    global s
    if anchor not in s: raise RuntimeError("Missing V1.6 events anchor: "+anchor)
    s=s.replace(anchor,text+anchor,1)
inject(" Map<String,dynamic>? railData;",'''
 Map<String,dynamic>? eventData;
 DateTime? lastEventLoad;
 bool eventBusy=false;
''')
inject(" Future<void> refresh() async {",'''
 Future<void> loadEvents(Position p) async {
   if(eventBusy||!active)return;
   if(lastEventLoad!=null &&
       DateTime.now().difference(lastEventLoad!).inMinutes<5)return;
   eventBusy=true;
   try {
     final uri=Uri.parse('$api/paris-events').replace(queryParameters:{
       'lat':'${p.latitude}','lon':'${p.longitude}'
     });
     final response=await http.get(uri).timeout(const Duration(seconds:50));
     if(response.statusCode==200 && mounted && active){
       final result=Map<String,dynamic>.from(jsonDecode(response.body) as Map);
       setState((){eventData=result;lastEventLoad=DateTime.now();});
     }
   }catch(_) {
     // Keep official taxi station features functional when agenda is down.
   }finally{eventBusy=false;}
 }
''')
inject(" loadRail(p);",''' loadEvents(p);
''')
inject("           const Text('AÉROPORTS · HORS CLASSEMENT',", '''
           if(eventData!=null) ...[
             Container(
               padding:const EdgeInsets.all(14),
               decoration:BoxDecoration(
                 color:surface,borderRadius:BorderRadius.circular(20)),
               child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
                 const Row(children:[
                   Icon(Icons.event_available_outlined,color:mint,size:19),
                   SizedBox(width:8),
                   Text('SORTIES & ÉVÉNEMENTS',
                     style:TextStyle(color:mint,fontWeight:FontWeight.w800)),
                 ]),
                 const SizedBox(height:5),
                 Text('Agenda Ville de Paris · ${eventData!['status']}',
                   style:const TextStyle(color:soft,fontSize:11)),
                 const SizedBox(height:9),
                 if((eventData!['events'] as List? ?? []).isEmpty)
                   const Text('Aucun événement pertinent trouvé dans cette fenêtre.',
                     style:TextStyle(color:soft,fontSize:12)),
                 for(final event in
                     (eventData!['events'] as List? ?? []).take(8))
                   Container(
                     margin:const EdgeInsets.only(bottom:8),
                     padding:const EdgeInsets.all(11),
                     decoration:BoxDecoration(
                       color:const Color(0xff20362d),
                       borderRadius:BorderRadius.circular(13)),
                     child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
                       Text('${event['title']}',maxLines:2,
                         overflow:TextOverflow.ellipsis,
                         style:const TextStyle(fontWeight:FontWeight.bold,fontSize:13)),
                       const SizedBox(height:4),
                       Text('${event['venue']} · ${event['distance_km']} km',
                         style:const TextStyle(color:soft,fontSize:11)),
                       Text('Fin publiée : ${event['end_local']} · '
                         '${event['minutes_to_end']} min restantes',
                         style:const TextStyle(color:mint,fontSize:12)),
                       if(event['route_status']=='live')
                         Text('Trajet TomTom : ${event['route_duration_min']} min'
                           ' · bouchons +${event['traffic_delay_min']} min',
                           style:const TextStyle(color:soft,fontSize:11)),
                       const SizedBox(height:5),
                       Row(children:[
                         TextButton.icon(
                           onPressed:()=>navigate(event),
                           icon:const Icon(Icons.navigation_outlined,size:16),
                           label:const Text('Itinéraire')),
                         const Spacer(),
                         if(event['url']!=null && '${event['url']}'.startsWith('https://'))
                           IconButton(
                             tooltip:'Voir l’événement',
                             onPressed:()=>launchUrl(Uri.parse('${event['url']}')),
                             icon:const Icon(Icons.open_in_new,size:17,color:mint)),
                       ]),
                     ]),
                   ),
                 const Text('Fin programmée non garantie. '
                   'Aucune fréquentation ni demande de taxis mesurée. '
                   'Stationner uniquement aux emplacements autorisés.',
                   style:TextStyle(color:soft,fontSize:10)),
               ])),
             const SizedBox(height:14),
           ],
''')
mobile.write_text(s,encoding="utf-8")
print("V1.6 events radar applied")
