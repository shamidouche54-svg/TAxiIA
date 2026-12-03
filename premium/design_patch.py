
"""Final Flutter UI overlay after all data and service patches; no backend changes."""
from pathlib import Path
import shutil
root = Path(__file__).resolve().parents[1]/"taxispot_ai/mobile/lib"
dest=root/"taxispot_ui"
dest.mkdir(parents=True,exist_ok=True)
shutil.copyfile(Path(__file__).parent/"ui/taxi_components.dart",dest/"taxi_components.dart")
shutil.copyfile(Path(__file__).parent/"ui/map_pins.dart",dest/"map_pins.dart")

dart=root/"main.dart"
s=dart.read_text(encoding="utf-8")
if "import 'package:flutter/material.dart';" not in s:
    raise RuntimeError("Missing Material import")
s=s.replace("import 'package:flutter/material.dart';",
            "import 'package:flutter/material.dart';\nimport 'taxispot_ui/taxi_components.dart' as ux;\nimport 'taxispot_ui/map_pins.dart' as mp;",1)
anchor=" Map<String,dynamic>? eventData;"
if anchor not in s:
    raise RuntimeError("The events module must be applied before the design")
s=s.replace(anchor,"""
 dynamic focusedStation;
 int dashboardPage=0;
 bool lightUi=false;
 final DraggableScrollableController dashboardSheet=DraggableScrollableController();
""" + anchor,1)
start=s.index(" @override Widget build(BuildContext context)")
s=s[:start]+r'''
 void openPlaceSearch(){
   final input=TextEditingController();
   showModalBottomSheet<void>(context:context,isScrollControlled:true,
     backgroundColor:ux.TaxiColors.panel(lightUi),
     shape:const RoundedRectangleBorder(borderRadius:
       BorderRadius.vertical(top:Radius.circular(26))),
     builder:(popup)=>StatefulBuilder(builder:(popup,redraw){
       final options=<Map<String,dynamic>>[];
       for(final st in rows)options.add({...Map<String,dynamic>.from(st as Map),
         'kind':'Station taxi'});
       for(final ev in (eventData?['events'] as List? ?? []))
         options.add({...Map<String,dynamic>.from(ev as Map),
           'name':'${ev['title']}','kind':'Événement'});
       options.addAll([
         {'name':'Aéroport CDG','kind':'Aéroport','lat':49.0097,'lon':2.5479},
         {'name':'Aéroport Orly','kind':'Aéroport','lat':48.7262,'lon':2.3652},
       ]);
       final q=input.text.toLowerCase().trim();
       final matches=options.where((e)=>q.isEmpty ||
         '${e['name']}'.toLowerCase().contains(q)).take(35).toList();
       return Padding(
         padding:EdgeInsets.only(bottom:MediaQuery.viewInsetsOf(popup).bottom),
         child:FractionallySizedBox(heightFactor:.76,
           child:SafeArea(top:false,child:Padding(
             padding:const EdgeInsets.fromLTRB(18,16,18,8),
             child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
               Text('Rechercher une destination',style:TextStyle(
                 fontSize:20,fontWeight:FontWeight.w800,
                 color:ux.TaxiColors.foreground(lightUi))),
               const SizedBox(height:12),
               TextField(controller:input,autofocus:false,
                 style:TextStyle(color:ux.TaxiColors.foreground(lightUi)),
                 decoration:InputDecoration(
                   hintText:'Station, événement, aéroport…',
                   prefixIcon:const Icon(Icons.search),
                   border:OutlineInputBorder(borderRadius:BorderRadius.circular(16))),
                 onChanged:(_)=>redraw((){})),
               const SizedBox(height:8),
               Expanded(child:matches.isEmpty
                 ?ux.TaxiEmpty(light:lightUi,text:'Aucun résultat dans les données chargées.')
                 :ListView.separated(
                   itemCount:matches.length,
                   separatorBuilder:(_,__)=>const SizedBox(height:6),
                   itemBuilder:(_,i){
                     final item=matches[i];
                     return ux.TaxiDestination(light:lightUi,
                       icon:item['kind']=='Aéroport'?Icons.flight:
                         item['kind']=='Événement'?Icons.event:Icons.local_taxi,
                       title:'${item['name']}',subtitle:'${item['kind']}',
                       onTap:(){
                         Navigator.pop(popup);
                         navigate(item);
                       });
                   })),
             ]),
           ))),
       );
     }));
 }

 void expandDashboard(){
   if(dashboardSheet.isAttached){
     dashboardSheet.animateTo(.74,
       duration:const Duration(milliseconds:220),curve:Curves.easeOutCubic);
   }
 }

 @override Widget build(BuildContext context){
   final accent=ux.TaxiColors.accent(lightUi);
   final foreground=ux.TaxiColors.foreground(lightUi);
   final muted=ux.TaxiColors.muted(lightUi);
   final panel=ux.TaxiColors.panel(lightUi);
   final center=pos==null?const LatLng(48.8566,2.3522):
     LatLng(pos!.latitude,pos!.longitude);
   final primary=rows.isEmpty?null:rows.first;
   final selection=(focusedStation!=null && rows.any((x)=>x['id']==focusedStation['id']))
     ?rows.firstWhere((x)=>x['id']==focusedStation['id']):primary;
   final forecast=marketData?['forecast'];
   final routeReady=selection!=null && selection['routing_status']=='live';
   final events=(eventData?['events'] as List? ?? []);
   final hotspots=(intel?['places'] as List? ?? []);
   final traffic=marketData?['traffic'];
   final time=lastMarket??lastIntel??lastEventLoad;
   final updated=time==null?'Pas encore actualisé':
     'MAJ ${time.hour.toString().padLeft(2,'0')}:${time.minute.toString().padLeft(2,'0')}';
   final stationStatus=stale?'stale':rows.isNotEmpty?'live':
     active?'loading':'needs_configuration';

   Widget smallAction(IconData icon,String name,VoidCallback onTap,
       {bool enabled=true})=>Semantics(label:name,button:true,
       child:Material(
         color:panel,borderRadius:BorderRadius.circular(16),
         elevation:2,
         child:InkWell(
           onTap:enabled?onTap:null,
           borderRadius:BorderRadius.circular(16),
           child:SizedBox(width:48,height:48,
             child:Icon(icon,color:enabled?foreground:muted,size:24))),
       ));

   Widget sectionTitle(String value,IconData icon)=>Padding(
     padding:const EdgeInsets.only(top:16,bottom:9),
     child:ux.TaxiLabel(label:value,icon:icon,light:lightUi));

   Widget subsection(String value,String status,String info)=>Padding(
     padding:const EdgeInsets.only(bottom:8),
     child:ux.TaxiPanel(light:lightUi,
       child:Row(children:[
         Expanded(child:Column(crossAxisAlignment:CrossAxisAlignment.start,
           children:[
             Text(value,style:TextStyle(color:foreground,
               fontWeight:FontWeight.w700,fontSize:13)),
             const SizedBox(height:3),
             Text(info,maxLines:3,
               style:TextStyle(color:muted,fontSize:12)),
           ])),
         const SizedBox(width:8),
         ux.TaxiStatus(status:status,light:lightUi),
       ])));

   Widget stationTile(dynamic item,int index){
     final routed=item['routing_status']=='live';
     final reason=routed
       ?'${item['route_duration_min']} min de route · +${item['traffic_delay_min']} min trafic'
       :'${item['distance_km']} km à vol d’oiseau · route non confirmée';
     return Padding(padding:const EdgeInsets.only(bottom:8),
       child:ux.TaxiDestination(
         light:lightUi,title:'${item['name']}',
         subtitle:reason,
         detail:'Potentiel simulé ${item['ca_hour']} €/h · attente hypothétique ${item['wait_min']} min',
         icon:Icons.local_taxi_rounded,
         onTap:(){
           setState(()=>focusedStation=item);
           expandDashboard();
         }));
   }

   Widget eventTile(dynamic ev){
     final routed=ev['route_status']=='live';
     return Padding(padding:const EdgeInsets.only(bottom:8),
       child:ux.TaxiDestination(light:lightUi,
         icon:Icons.event_available_outlined,
         title:'${ev['title']}',
         subtitle:'${ev['venue']} · fin annoncée ${ev['end_local']}',
         detail:routed
           ?'${ev['route_duration_min']} min de route · fin prévue dans ${ev['minutes_to_end']} min'
           :'Fin prévue dans ${ev['minutes_to_end']} min · trajet non vérifié',
         onTap:()=>navigate(ev)));
   }

   return Scaffold(
     backgroundColor:ux.TaxiColors.background(lightUi),
     body:Stack(children:[
       Positioned.fill(child:FlutterMap(
         mapController:map,
         options:MapOptions(initialCenter:center,initialZoom:13),
         children:[
           TileLayer(
             urlTemplate:'https://a.tile.openstreetmap.fr/osmfr/{z}/{x}/{y}.png',
             userAgentPackageName:'fr.taxispot.taxispot_ai',
             maxNativeZoom:20),
           if(pos!=null)CircleLayer(circles:[
             CircleMarker(point:center,radius:actualRadius*1000,
               useRadiusInMeter:true,color:accent.withValues(alpha:.04),
               borderColor:accent.withValues(alpha:.55),borderStrokeWidth:1),
           ]),

           MarkerLayer(markers:[
             if(pos!=null)Marker(
               point:center,width:52,height:52,
               child:Semantics(label:'Ma position GPS',child:Container(
                 decoration:BoxDecoration(
                   color:Colors.white,shape:BoxShape.circle,
                   border:Border.all(color:const Color(0xFF2F8DF5),width:3),
                   boxShadow:[BoxShadow(color:Colors.black.withValues(alpha:.21),
                     blurRadius:9,offset:const Offset(0,2))]),
                 child:const Icon(Icons.navigation_rounded,
                   size:26,color:Color(0xFF2073D7))))),
             // Do not overwhelm the map with markers. Full list is retained.
             for(final item in rows.take(65))
               if(item['lat'] is num && item['lon'] is num)
                 Marker(
                   point:LatLng(
                     (item['lat'] as num).toDouble(),
                     (item['lon'] as num).toDouble()),
                   width:54,height:58,
                   child:mp.TaxiMapPin(
                     highlighted:item['id']==selection['id'],
                     icon:Icons.local_taxi_rounded,
                     background:item['id']==selection['id']
                       ?const Color(0xFF43D6B0):const Color(0xFF16877A),
                     semanticsLabel:'Station de taxi : ${item['name']}',
                     onTap:(){
                       setState(()=>focusedStation=item);
                       expandDashboard();
                     })),
             if(dashboardPage==1)
               for(final ev in events.take(12))
                 if(ev['lat'] is num && ev['lon'] is num)
                   Marker(point:LatLng(
                     (ev['lat'] as num).toDouble(),
                     (ev['lon'] as num).toDouble()),
                     width:50,height:56,
                     child:mp.TaxiMapPin(
                       icon:Icons.music_note_rounded,
                       background:const Color(0xFFBC7950),
                       semanticsLabel:'Événement : ${ev['title']}',
                       onTap:(){
                         setState(()=>dashboardPage=1);
                         expandDashboard();
                       })),
             if(dashboardPage==1)
               for(final place in hotspots.take(7))
                 if(place['lat'] is num && place['lon'] is num)
                   Marker(point:LatLng(
                     (place['lat'] as num).toDouble(),
                     (place['lon'] as num).toDouble()),
                     width:45,height:49,
                     child:mp.TaxiMapPin(
                       icon:place['category']=='gare'?Icons.train_rounded:
                         place['category']=='hotel'?Icons.hotel_rounded:
                         Icons.theater_comedy_rounded,
                       background:const Color(0xFF526C86),
                       semanticsLabel:'Point d’intérêt : ${place['name']}',
                       onTap:(){
                         setState(()=>dashboardPage=1);
                         expandDashboard();
                       })),
           ]),
           RichAttributionWidget(attributions:[
             TextSourceAttribution('© OpenStreetMap contributors',
               onTap:()=>launchUrl(Uri.parse(
                 'https://www.openstreetmap.org/copyright'))),
             TextSourceAttribution('Fond © OpenStreetMap France',
               onTap:()=>launchUrl(Uri.parse('https://www.openstreetmap.fr/'))),
           ]),
         ],
       )),

       Positioned(
         left:14,bottom:MediaQuery.sizeOf(context).height*.315,
         child:mp.TaxiMapLegend(light:lightUi)),
       Positioned(
         right:14,bottom:MediaQuery.sizeOf(context).height*.325,
         child:Column(children:[
           smallAction(Icons.add_rounded,'Zoom avant',
             ()=>map.move(map.camera.center,map.camera.zoom+1)),
           const SizedBox(height:8),
           smallAction(Icons.remove_rounded,'Zoom arrière',
             ()=>map.move(map.camera.center,map.camera.zoom-1)),
         ])),
       SafeArea(child:Padding(
         padding:const EdgeInsets.fromLTRB(14,8,14,0),
         child:Column(mainAxisSize:MainAxisSize.min,children:[
           Container(
             padding:const EdgeInsets.fromLTRB(14,8,8,8),
             decoration:BoxDecoration(color:panel,
               borderRadius:BorderRadius.circular(22),
               boxShadow:[BoxShadow(color:Colors.black.withValues(alpha:.12),
                 blurRadius:20,offset:const Offset(0,5))]),
             child:Row(children:[
               Container(width:40,height:40,decoration:BoxDecoration(
                 color:accent,borderRadius:BorderRadius.circular(13)),
                 child:const Icon(Icons.local_taxi_rounded,color:Colors.black)),
               const SizedBox(width:10),
               Expanded(child:Column(crossAxisAlignment:CrossAxisAlignment.start,
                 children:[
                   Text('TaxiSpot AI',style:TextStyle(
                     color:foreground,fontSize:19,fontWeight:FontWeight.w900)),
                   Text('COPILOTE PARISIEN',style:TextStyle(
                     color:muted,fontSize:11,fontWeight:FontWeight.w600,
                     letterSpacing:1)),
                 ])),
               IconButton(tooltip:'Mode jour ou nuit',
                 onPressed:()=>setState(()=>lightUi=!lightUi),
                 icon:Icon(lightUi?Icons.dark_mode_outlined:Icons.light_mode_outlined,
                   color:foreground)),
               IconButton(tooltip:'Actualiser les données',
                 onPressed:active?refresh:null,
                 icon:Icon(Icons.refresh,color:foreground)),
             ])),
           const SizedBox(height:8),
           Row(children:[
             Expanded(child:SizedBox(height:48,
               child:FilledButton.icon(onPressed:active?stop:start,
                 icon:Icon(active?Icons.pause_circle_outline:Icons.play_arrow_rounded),
                 label:Text(active?'Terminer le service':'Démarrer le service',
                   maxLines:1,overflow:TextOverflow.ellipsis),
                 style:FilledButton.styleFrom(
                   backgroundColor:active?ux.TaxiColors.deep:accent,
                   foregroundColor:active?Colors.white:Colors.black,
                   shape:RoundedRectangleBorder(
                     borderRadius:BorderRadius.circular(16)))))),
             const SizedBox(width:8),
             smallAction(alerts?Icons.notifications_active_outlined:
                 Icons.notifications_off_outlined,'Activer ou couper les alertes',
                 ()=>setState(()=>alerts=!alerts)),
             const SizedBox(width:8),
             smallAction(Icons.my_location_rounded,'Recentrer la carte',
               ()=>map.move(center,13),enabled:pos!=null),
           ]),
         ]),
       )),
       DraggableScrollableSheet(
         controller:dashboardSheet,initialChildSize:.30,minChildSize:.23,
         maxChildSize:.92,snap:true,snapSizes:const [.30,.60,.92],
         builder:(context,scrollController)=>Container(
           decoration:BoxDecoration(color:panel,
             borderRadius:const BorderRadius.vertical(top:Radius.circular(28)),
             boxShadow:[BoxShadow(color:Colors.black.withValues(alpha:.23),
               blurRadius:25,offset:const Offset(0,-5))]),
           child:ListView(controller:scrollController,
             padding:EdgeInsets.fromLTRB(16,6,16,
               20+MediaQuery.paddingOf(context).bottom),
             children:[
               Center(child:Container(width:44,height:5,
                 margin:const EdgeInsets.only(bottom:12),
                 decoration:BoxDecoration(color:muted.withValues(alpha:.5),
                   borderRadius:BorderRadius.circular(8)))),
               Row(children:[
                 Expanded(child:Text(
                   selection==null?'Où se positionner ?':
                     '${selection['name']}',
                   maxLines:1,overflow:TextOverflow.ellipsis,
                   style:TextStyle(fontSize:19,fontWeight:FontWeight.w800,
                     color:foreground))),
                 ux.TaxiStatus(status:stationStatus,light:lightUi),
               ]),
               const SizedBox(height:6),
               if(selection==null)
                 Text(active?message:
                   'Démarrez votre service pour découvrir les stations.',
                   style:TextStyle(color:muted,fontSize:13))
               else ...[
                 Text('Meilleure piste selon un classement estimé',
                   style:TextStyle(color:muted,fontSize:12)),
                 const SizedBox(height:8),
                 Wrap(spacing:16,runSpacing:8,children:[
                   ux.TaxiMetric(light:lightUi,icon:Icons.route_outlined,
                     value:routeReady?'${selection['route_duration_min']} min':'N/D',
                     label:'trajet'),
                   ux.TaxiMetric(light:lightUi,icon:Icons.toll_outlined,
                     value:'${selection['ca_hour']} €/h',label:'simulés'),
                   ux.TaxiMetric(light:lightUi,icon:Icons.verified_user_outlined,
                     value:'Limitée',label:'fiabilité'),
                 ]),
               ],
               const SizedBox(height:10),
               Row(children:[
                 Expanded(child:SizedBox(height:50,
                   child:FilledButton.icon(
                     onPressed:selection==null?null:()=>navigate(selection),
                     icon:const Icon(Icons.navigation_rounded),
                     label:const Text('Naviguer'),
                     style:FilledButton.styleFrom(
                       backgroundColor:accent,foregroundColor:Colors.black,
                       textStyle:const TextStyle(fontWeight:FontWeight.w800),
                       shape:RoundedRectangleBorder(
                         borderRadius:BorderRadius.circular(15)))))),
                 const SizedBox(width:8),
                 SizedBox(height:50,width:52,child:OutlinedButton(
                   onPressed:openPlaceSearch,
                   style:OutlinedButton.styleFrom(padding:EdgeInsets.zero,
                     side:BorderSide(color:muted.withValues(alpha:.4)),
                     shape:RoundedRectangleBorder(
                       borderRadius:BorderRadius.circular(15))),
                   child:Icon(Icons.search,color:foreground,size:24))),
               ]),
               const SizedBox(height:8),
               Text('$updated · Estimations non garanties',
                 style:TextStyle(color:muted,fontSize:11)),
               const SizedBox(height:12),
               SingleChildScrollView(scrollDirection:Axis.horizontal,
                 child:Row(children:[
                   for(final tab in ['Stations','Événements','Données'])
                     Padding(padding:const EdgeInsets.only(right:8),
                       child:ChoiceChip(label:Text(tab),
                         selected:dashboardPage==
                           ['Stations','Événements','Données'].indexOf(tab),
                         selectedColor:accent,
                         labelStyle:TextStyle(
                           fontWeight:FontWeight.w700,fontSize:13,
                           color:dashboardPage==
                             ['Stations','Événements','Données'].indexOf(tab)
                             ?Colors.black:foreground),
                         onSelected:(_)=>setState(()=>dashboardPage=
                           ['Stations','Événements','Données'].indexOf(tab)))),
                 ])),
               if(dashboardPage==0) ...[
                 sectionTitle('Stations de taxi',Icons.local_taxi_rounded),
                 SingleChildScrollView(scrollDirection:Axis.horizontal,
                   child:Row(children:[
                     for(final r in [5.0,10.0,20.0,30.0])
                       Padding(padding:const EdgeInsets.only(right:7),
                         child:ChoiceChip(label:Text('${r.toInt()} km'),
                           selected:radius==r,
                           labelStyle:TextStyle(
                             color:radius==r?Colors.black:foreground),
                           selectedColor:accent,
                           onSelected:(_){
                             setState(()=>radius=r);
                             if(active)refresh();
                           })),
                     Row(children:[
                       Text('Auto',style:TextStyle(color:muted,fontSize:12)),
                       Switch(value:autoExpand,activeThumbColor:accent,
                         onChanged:(v){
                           setState(()=>autoExpand=v);
                           if(active)refresh();
                         }),
                     ]),
                   ])),
                 const SizedBox(height:7),
                 if(rows.isEmpty)ux.TaxiEmpty(
                   light:lightUi,text:active?message:
                     'Aucune station recherchée : démarrez le service.')
                 else for(var i=0;i<rows.length;i++)stationTile(rows[i],i),
                 sectionTitle('Aéroports',Icons.flight_takeoff),
                 ux.TaxiDestination(light:lightUi,title:'Paris CDG',
                   subtitle:'Navigation, aucune attente de taxis vérifiée',
                   icon:Icons.flight_takeoff,
                   onTap:()=>navigate({'lat':49.0097,'lon':2.5479})),
                 const SizedBox(height:7),
                 ux.TaxiDestination(light:lightUi,title:'Paris Orly',
                   subtitle:'Navigation, aucune attente de taxis vérifiée',
                   icon:Icons.flight_takeoff,
                   onTap:()=>navigate({'lat':48.7262,'lon':2.3652})),
               ] else if(dashboardPage==1) ...[
                 sectionTitle('Sorties à proximité',Icons.event),
                 subsection('Agenda Ville de Paris',
                   eventData?['status']??'loading',
                   'Horaires publiés, affluence non mesurée'),
                 if(events.isEmpty)ux.TaxiEmpty(light:lightUi,
                   text:eventData==null?'Agenda en cours de chargement':
                     'Aucun événement exploitable dans cette fenêtre.')
                 else for(final ev in events.take(12))eventTile(ev),
                 sectionTitle('Pôles proches',Icons.location_city_outlined),
                 if(hotspots.isEmpty)ux.TaxiEmpty(light:lightUi,
                   text:'Lieux non disponibles actuellement.')
                 else for(final item in hotspots.take(8))
                   Padding(padding:const EdgeInsets.only(bottom:7),
                     child:ux.TaxiDestination(light:lightUi,
                       icon:item['category']=='gare'?Icons.train:
                         item['category']=='hotel'?Icons.hotel:
                         Icons.theater_comedy,
                       title:'${item['name']}',
                       subtitle:'${item['distance_km']} km · position uniquement',
                       onTap:()=>navigate(item))),
               ] else ...[
                 sectionTitle('Fiabilité des sources',Icons.fact_check_outlined),
                 subsection('Trafic TomTom',
                   traffic?['status']??'loading',
                   traffic?['data']==null?'Pas de trafic confirmé':
                     'Vitesse proche : ${traffic?['data']['current_speed_kmh']} km/h. '
                     'Temps d’itinéraire sur les fiches station.'),
                 subsection('Événements',
                   eventData?['status']??'loading',
                   'Horaires annoncés, fréquentation inconnue'),
                 subsection('SNCF',
                   railData?['sncf']?['status']??'needs_configuration',
                   'Prochains trains uniquement si la source fonctionne'),
                 subsection('RER / PRIM',
                   railData?['rer']?['status']??'needs_configuration',
                   'Données non connectées : aucun comptage de voyageurs'),
                 subsection('Vols CDG / Orly',
                   marketData?['airports']?['status']??'needs_configuration',
                   'Les vols ne donnent pas le nombre de taxis disponibles'),
                 subsection('Météo',
                   intel?['quality']?['weather']??'loading',
                   intel?['weather']==null?'Météo indisponible':
                     '${intel?['weather']['temperature_c']} °C · '
                     'Pluie ${intel?['weather']['precipitation_mm']} mm'),
                 sectionTitle('Indice de contexte',Icons.analytics_outlined),
                 ux.TaxiPanel(light:lightUi,child:Column(
                   crossAxisAlignment:CrossAxisAlignment.start,children:[
                     Text(forecast==null?'Non calculé':
                       '${forecast['index']}/100 · ${forecast['confidence']}',
                       style:TextStyle(fontSize:20,fontWeight:FontWeight.w800,
                         color:foreground)),
                     const SizedBox(height:4),
                     Text('Heuristique non entraînée sur les courses réelles. '
                       'Ne représente pas une probabilité de client.',
                       style:TextStyle(color:muted,fontSize:12)),
                   ])),
                 const SizedBox(height:9),
                 if(rows.isNotEmpty)OutlinedButton.icon(
                   onPressed:()=>reportCount(rows.first),
                   icon:const Icon(Icons.add_circle_outline),
                   label:const Text('Signaler les taxis visibles')),
                 const SizedBox(height:12),
                 ux.TaxiEmpty(light:lightUi,icon:Icons.shield_outlined,
                   text:'Éviter toute manipulation prolongée en conduite. '
                     'Scores, attente et recettes restent hypothétiques.'),
               ],
             ]),
         )),
     ]),
   );
 }
}
'''
dart.write_text(s,encoding="utf-8")
print("Map-first TaxiSpot V2 UI applied")
