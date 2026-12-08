
from pathlib import Path
root = Path(__file__).resolve().parents[1] / "taxispot_ai"
dart = root / "mobile/lib/main.dart"
backend = root / "backend/main.py"
s = dart.read_text(encoding="utf-8")
def replace(old, new):
    global s
    if old not in s: raise RuntimeError("Patch incompatible: " + old[:80])
    s = s.replace(old, new, 1)

replace("void main()=>runApp(MaterialApp(theme:ThemeData.dark(useMaterial3:true),home:const Home()));",
"""void main()=>runApp(MaterialApp(debugShowCheckedModeBanner:false,
  theme:ThemeData(useMaterial3:true,brightness:Brightness.dark,
    scaffoldBackgroundColor:const Color(0xff0C1714),
    colorScheme:ColorScheme.fromSeed(seedColor:const Color(0xff6EF2B5),
      brightness:Brightness.dark)),home:const Home()));""")
replace(" Position? pos; StreamSubscription<Position>? sub; Timer? timer;",
""" Position? pos; StreamSubscription<Position>? sub; Timer? timer;
 double radius=5, actualRadius=5; bool autoExpand=true;""")
start=s.index(" final uri=Uri.parse('$api/recommendations')")
end=s.index(" if(list.isNotEmpty){",start)
s=s[:start]+"""
 Future<dynamic> fetch(double r) async {
   final uri=Uri.parse('$api/recommendations').replace(queryParameters:{
     'lat':'${p.latitude}','lon':'${p.longitude}','radius':'$r'
   });
   final response=await http.get(uri).timeout(const Duration(seconds:55));
   if(response.statusCode!=200) throw Exception('Serveur ${response.statusCode}');
   return jsonDecode(response.body);
 }
 double searched=radius;
 var data=await fetch(searched);
 var list=data['stations'] as List;
 if(autoExpand && list.isEmpty) {
   for(final next in [10.0,20.0,30.0]) {
     if(next<=searched)continue;
     searched=next;
     data=await fetch(searched);
     list=data['stations'] as List;
     if(list.isNotEmpty)break;
   }
 }
 if(!mounted||token!=session||!active)return;
 setState(() {
   rows=list;
   actualRadius=searched;
   stale=data['stale']==true;
   message=list.isEmpty?'Aucune station recensée':'${list.length} stations trouvées';
 });
"""+s[end:]

start=s.index(" @override Widget build(BuildContext context)")
s=s[:start]+"""
 @override Widget build(BuildContext context){
   const mint=Color(0xff6EF2B5);
   const surface=Color(0xff172923);
   const soft=Color(0xff9DB7AB);
   final center=pos==null?const LatLng(48.8566,2.3522):
     LatLng(pos!.latitude,pos!.longitude);
   final top=rows.isEmpty?null:rows.first;
   Widget radiusChip(double n)=>Padding(
     padding:const EdgeInsets.only(right:5),
     child:ChoiceChip(label:Text('${n.toInt()} km'),
       selected:radius==n,selectedColor:mint,
       labelStyle:TextStyle(fontSize:11,fontWeight:FontWeight.bold,
         color:radius==n?const Color(0xff0C1714):Colors.white),
       onSelected:(_){setState(()=>radius=n);refresh();}));
   Widget station(dynamic item,{bool featured=false})=>
     Container(margin:const EdgeInsets.only(bottom:10),
       padding:const EdgeInsets.all(14),
       decoration:BoxDecoration(
         color:featured?const Color(0xff1C3B2E):surface,
         borderRadius:BorderRadius.circular(20),
         border:Border.all(color:featured?mint.withOpacity(.4):Colors.transparent)),
       child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
         if(featured)const Padding(padding:EdgeInsets.only(bottom:9),
           child:Text('✦  MEILLEURE PISTE ESTIMÉE',
             style:TextStyle(fontSize:10,color:mint,letterSpacing:1.2,
             fontWeight:FontWeight.bold))),
         Row(children:[
           CircleAvatar(backgroundColor:mint.withOpacity(.12),
             child:const Icon(Icons.local_taxi_rounded,color:mint)),
           const SizedBox(width:10),
           Expanded(child:Column(crossAxisAlignment:CrossAxisAlignment.start,
             children:[
               Text(item['name'].toString(),maxLines:2,
                 overflow:TextOverflow.ellipsis,
                 style:TextStyle(fontSize:featured?19:15,
                   fontWeight:FontWeight.w800)),
               Text('${item['distance_km']} km à vol d’oiseau',
                 style:const TextStyle(color:soft,fontSize:12)),
             ])),
           Text('${item['score']}/100',style:const TextStyle(
             color:mint,fontWeight:FontWeight.bold)),
         ]),
         const SizedBox(height:10),
         Text('Potentiel simulé : ${item['ca_hour']} €/h',
           style:const TextStyle(color:mint,fontWeight:FontWeight.bold)),
         const SizedBox(height:4),
         Text('Attente hypothétique : ${item['wait_min']} min',
           style:const TextStyle(color:soft,fontSize:12)),
         const SizedBox(height:10),
         SizedBox(width:double.infinity,child:FilledButton.icon(
           onPressed:()=>navigate(item),
           icon:const Icon(Icons.navigation_outlined),
           label:const Text('Ouvrir l’itinéraire'),
           style:FilledButton.styleFrom(backgroundColor:mint,
             foregroundColor:const Color(0xff0C1714)))),
       ]));
   return Scaffold(
     appBar:AppBar(toolbarHeight:72,backgroundColor:Colors.transparent,
       title:const Column(crossAxisAlignment:CrossAxisAlignment.start,
         children:[
           Text('TaxiSpot AI',style:TextStyle(fontSize:25,
             fontWeight:FontWeight.w900)),
           Text('COPILOTE TAXI · PARIS',
             style:TextStyle(fontSize:10,letterSpacing:1.5,color:mint)),
         ]),
       actions:[
         IconButton(onPressed:active?refresh:null,
           icon:const Icon(Icons.refresh_rounded)),
         IconButton(onPressed:()=>setState(()=>alerts=!alerts),
           icon:Icon(alerts?Icons.notifications_active_outlined:
             Icons.notifications_off_outlined,color:mint)),
       ]),
     body:SafeArea(child:Column(children:[
       Padding(padding:const EdgeInsets.fromLTRB(14,0,14,8),
         child:Column(children:[
           SizedBox(width:double.infinity,height:48,
             child:FilledButton.icon(
               onPressed:active?stop:start,
               icon:Icon(active?Icons.stop_circle_outlined:Icons.play_arrow),
               label:Text(active?'EN SERVICE · TERMINER':'DÉMARRER MON SERVICE'),
               style:FilledButton.styleFrom(
                 backgroundColor:active?const Color(0xff294B3D):mint,
                 foregroundColor:active?mint:const Color(0xff0C1714)))),
           const SizedBox(height:7),
           Row(children:[
             ...[5.0,10.0,20.0,30.0].map(radiusChip),
             const Spacer(),
             IconButton(onPressed:pos==null?null:()=>map.move(center,12),
               icon:const Icon(Icons.my_location,color:mint)),
           ]),
           Row(children:[
             Expanded(child:Text(message,style:const TextStyle(
               color:soft,fontSize:12),maxLines:1,
               overflow:TextOverflow.ellipsis)),
             const Text('Auto',style:TextStyle(color:soft,fontSize:11)),
             Transform.scale(scale:.7,child:Switch(
               value:autoExpand,
               onChanged:(v){setState(()=>autoExpand=v);refresh();})),
           ]),
         ])),
       Expanded(flex:5,child:Padding(
         padding:const EdgeInsets.symmetric(horizontal:12),
         child:ClipRRect(borderRadius:BorderRadius.circular(21),
           child:FlutterMap(mapController:map,
             options:MapOptions(initialCenter:center,initialZoom:11),
             children:[
               TileLayer(urlTemplate:
                 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                 userAgentPackageName:'fr.taxispot.taxispot_ai'),
               CircleLayer(circles:[
                 if(pos!=null)CircleMarker(point:center,
                   radius:actualRadius*1000,useRadiusInMeter:true,
                   color:mint.withOpacity(.06),borderColor:mint,
                   borderStrokeWidth:1),
               ]),
               MarkerLayer(markers:[
                 if(pos!=null)Marker(point:center,
                   child:const Icon(Icons.gps_fixed,color:Colors.blue)),
                 for(final item in rows)
                   Marker(point:LatLng(
                     (item['lat'] as num).toDouble(),
                     (item['lon'] as num).toDouble()),
                     width:40,height:40,
                     child:GestureDetector(
                       onTap:()=>navigate(item),
                       child:CircleAvatar(
                         backgroundColor:item==top?mint:
                           const Color(0xff173A2D),
                         child:Icon(Icons.local_taxi_rounded,size:20,
                           color:item==top?Colors.black:mint)))),
               ]),
               RichAttributionWidget(attributions:[
                 TextSourceAttribution('© OpenStreetMap contributors',
                   onTap:()=>launchUrl(Uri.parse(
                     'https://www.openstreetmap.org/copyright'))),
               ]),
             ])))),
       Expanded(flex:5,child:ListView(
         padding:const EdgeInsets.fromLTRB(14,14,14,16),
         children:[
           if(stale)const Text('Données anciennes ou indisponibles',
             style:TextStyle(color:Colors.orangeAccent)),
           if(top!=null)station(top,featured:true)
           else Container(padding:const EdgeInsets.all(20),
             decoration:BoxDecoration(color:surface,
               borderRadius:BorderRadius.circular(20)),
             child:Text(active?'Aucune station trouvée. Élargissez le rayon.':
               'Démarrez votre service pour voir les opportunités.',
               style:const TextStyle(color:soft))),
           const SizedBox(height:12),
           const Text('AÉROPORTS · HORS CLASSEMENT',
             style:TextStyle(fontSize:11,color:soft,letterSpacing:1)),
           Row(children:[
             Expanded(child:OutlinedButton.icon(
               onPressed:()=>navigate({'lat':49.0097,'lon':2.5479}),
               icon:const Icon(Icons.flight_takeoff),
               label:const Text('CDG'))),
             const SizedBox(width:8),
             Expanded(child:OutlinedButton.icon(
               onPressed:()=>navigate({'lat':48.7262,'lon':2.3652}),
               icon:const Icon(Icons.flight_takeoff),
               label:const Text('Orly'))),
           ]),
           const SizedBox(height:12),
           Text('CLASSEMENT · ${rows.length} STATIONS',
             style:const TextStyle(fontSize:11,color:soft,letterSpacing:1)),
           const SizedBox(height:8),
           for(final item in rows.skip(1))station(item),
           const Padding(padding:EdgeInsets.only(top:10),
             child:Text('Scores et recettes hypothétiques. '
               'Aucune file ni circulation en direct. '
               'Respecter les règles de stationnement et utiliser à l’arrêt.',
               style:TextStyle(fontSize:11,color:soft))),
         ])),
     ])));
 }
}
"""
dart.write_text(s,encoding="utf-8")
b=backend.read_text(encoding="utf-8")
if "le=5" not in b: raise RuntimeError("Backend incompatible")
b=b.replace("le=5","le=30").replace("version='1.0.0'","version='1.1.0'")
backend.write_text(b,encoding="utf-8")
print("Premium overlay applied successfully")


import shutil
shutil.copyfile(Path(__file__).with_name('signals.py'), backend.parent / 'signals.py')
b=backend.read_text(encoding="utf-8")
b += """
from signals import get_insights

@app.get('/insights')
async def insights_endpoint(
    lat:float=Query(ge=48.2,le=49.5),
    lon:float=Query(ge=1.5,le=3.7)
):
    return await get_insights(lat,lon)
"""
b=b.replace("version='1.1.0'","version='1.2.0'")
backend.write_text(b,encoding='utf-8')

s=dart.read_text(encoding='utf-8')
def inject(marker,addition):
    global s
    if marker not in s: raise RuntimeError("Missing V1.2 anchor: "+marker)
    s=s.replace(marker,addition+marker,1)

inject(" List<dynamic> rows=[];", """
 Map<String,dynamic>? intel; DateTime? lastIntel; bool intelBusy=false;
""")
inject(" Future<void> refresh() async {", """
 Future<void> loadIntel(Position point) async {
   if(intelBusy || !active) return;
   if(lastIntel!=null && DateTime.now().difference(lastIntel!).inMinutes<5)return;
   intelBusy=true;
   try {
     final uri=Uri.parse('$api/insights').replace(queryParameters:{
       'lat':'${point.latitude}','lon':'${point.longitude}'
     });
     final response=await http.get(uri).timeout(const Duration(seconds:35));
     if(response.statusCode==200 && mounted && active){
       final data=Map<String,dynamic>.from(jsonDecode(response.body) as Map);
       setState((){intel=data;lastIntel=DateTime.now();});
     }
   } catch(_){}
   finally {intelBusy=false;}
 }
""")
inject(" if(list.isNotEmpty){", """
 loadIntel(p);
""")
inject("           const Text('AÉROPORTS · HORS CLASSEMENT',", """
           if(intel!=null) ...[
             Container(
               padding:const EdgeInsets.all(14),
               decoration:BoxDecoration(
                 color:surface,borderRadius:BorderRadius.circular(20)),
               child:Column(
                 crossAxisAlignment:CrossAxisAlignment.start,children:[
                   const Row(children:[
                     Icon(Icons.radar,color:mint,size:19),
                     SizedBox(width:8),
                     Text('RADAR INTELLIGENT',
                       style:TextStyle(color:mint,
                         fontSize:12,fontWeight:FontWeight.w800)),
                   ]),
                   const SizedBox(height:8),
                   if(intel!['weather']!=null) ...[
                     Text('Météo : ${intel!['weather']['temperature_c']} °C',
                       style:const TextStyle(fontWeight:FontWeight.bold)),
                     Text('Précipitations ${intel!['weather']['precipitation_mm']} mm'
                       ' · Pluie sous 3 h : ${intel!['weather']['rain_probability_next_3h_pct'] ?? 'N/D'} %',
                       style:const TextStyle(color:soft,fontSize:12)),
                   ] else const Text('Météo indisponible',
                       style:TextStyle(color:soft,fontSize:12)),
                   for(final item in (intel!['signals'] as List? ?? []))
                     Padding(padding:const EdgeInsets.only(top:6),
                       child:Text('• ${item['label']} — ${item['description']}',
                         style:const TextStyle(color:soft,fontSize:11))),
                   const SizedBox(height:8),
                   const Text('Météo actualisée · aucune demande taxi mesurée',
                     style:TextStyle(color:soft,fontSize:10)),
                 ]),
             ),
             const SizedBox(height:14),
             const Text('PÔLES STRATÉGIQUES',
               style:TextStyle(fontSize:11,color:soft,letterSpacing:1)),
             const SizedBox(height:7),
             if((intel!['places'] as List? ?? []).isEmpty)
               const Text('Aucun lieu disponible pour le moment',
                 style:TextStyle(color:soft,fontSize:12)),
             for(final place in (intel!['places'] as List? ?? []).take(8))
               Container(
                 margin:const EdgeInsets.only(bottom:7),
                 decoration:BoxDecoration(
                   color:surface,borderRadius:BorderRadius.circular(13)),
                 child:ListTile(
                   dense:true,
                   leading:Icon(place['category']=='gare'?Icons.train_rounded:
                     place['category']=='hotel'?Icons.hotel_rounded:
                     Icons.theater_comedy_rounded,color:mint),
                   title:Text('${place['name']}',maxLines:1,
                     overflow:TextOverflow.ellipsis),
                   subtitle:Text('${place['category']} · ${place['distance_km']} km'
                     ' · stationnement non vérifié',
                     style:const TextStyle(color:soft,fontSize:11)),
                   trailing:const Icon(Icons.navigation_outlined,color:mint),
                   onTap:()=>navigate(place),
                 ),
               ),
             const Text('Lieux OpenStreetMap : pas de comptage de voyageurs ni '
               'de station taxi officiellement vérifiée.',
               style:TextStyle(color:soft,fontSize:10)),
             const SizedBox(height:14),
           ],
""")
dart.write_text(s,encoding='utf-8')
print('Applied V1.2 live weather and geographic radar')

# Automatically apply V1.3 when Render runs the existing build command.
import runpy as _runpy
_runpy.run_path(str(Path(__file__).with_name('market_patch.py')))

# Apply route ranking V1.4 after the market V1.3 patch.
_runpy.run_path(str(Path(__file__).with_name('routing_patch.py')))

# V1.5 SNCF/RER rail pulse.
_runpy.run_path(str(Path(__file__).with_name('rail_patch.py')))

# V1.6 Paris events from official City of Paris agenda.
_runpy.run_path(str(Path(__file__).with_name('events_patch.py')))

# V2 map-first design system and bottom panel overlay.
_runpy.run_path(str(Path(__file__).with_name('design_patch.py')))

# V2.2 TomTom traffic tiles and estimated opportunities after the map-first UI.
_runpy.run_path(str(Path(__file__).with_name('v22_patch.py')))

# V2.3: faster foreground OSM base tiles and bounded TomTom overlay.
_runpy.run_path(str(Path(__file__).with_name('map_fast_patch.py')))
