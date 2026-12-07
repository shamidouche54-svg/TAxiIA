
"""V2.2 — Real TomTom traffic raster overlay and clearly labeled estimated opportunities.

This patch runs after the V2.1 design overlay and keeps old screens' business methods.
"""
from pathlib import Path
import shutil

project=Path(__file__).resolve().parents[1]/"taxispot_ai"
backend=project/"backend/main.py"
ui=project/"mobile/lib/main.dart"
component_dir=project/"mobile/lib/taxispot_ui"
shutil.copyfile(Path(__file__).with_name("traffic_tiles.py"),
                backend.parent/"traffic_tiles.py")
shutil.copyfile(Path(__file__).parent/"ui/traffic_widgets.dart",
                component_dir/"traffic_widgets.dart")

api=backend.read_text(encoding="utf-8")
api+='''
from fastapi.responses import Response as BinaryResponse
from traffic_tiles import get_tile, status as tomtom_tile_status

@app.get('/traffic/status')
async def taxi_traffic_status(
    lat:float=Query(ge=48.0,le=49.5),
    lon:float=Query(ge=1.0,le=4.0)
):
    return await tomtom_tile_status(lat,lon)

@app.get('/traffic/tiles/{z}/{x}/{y}.png')
async def taxi_traffic_tile(z:int,x:int,y:int):
    content=await get_tile(z,x,y)
    return BinaryResponse(content=content,media_type='image/png',
        headers={'Cache-Control':'public, max-age=60',
                 'X-Content-Type-Options':'nosniff'})
'''
if "version='1.6.0'" not in api:
    raise RuntimeError("V2.2 requires the events V1.6 backend")
api=api.replace("version='1.6.0'","version='2.2.0'",1)
backend.write_text(api,encoding="utf-8")

s=ui.read_text(encoding="utf-8")
def replace(old,new):
    global s
    if old not in s:raise RuntimeError("V2.2 missing Flutter anchor: "+old[:100])
    s=s.replace(old,new,1)

replace("import 'taxispot_ui/map_pins.dart' as mp;",
        "import 'taxispot_ui/map_pins.dart' as mp;\n"
        "import 'taxispot_ui/traffic_widgets.dart' as tw;")

replace(" int dashboardPage=0;",'''
 int dashboardPage=0;
 bool wantsTraffic=true;
 bool showOpportunities=true;
 String trafficTileStatus='loading';
 String trafficTileMessage='Démarrez votre service pour vérifier TomTom';
 DateTime? lastTrafficProbe;
 DateTime? trafficCheckedAt;
 int trafficTileEpoch=0;
 bool trafficTileBusy=false;
''')

replace(" Future<void> loadMarket(Position p) async {",'''
 Future<void> loadTrafficMap(Position p,{bool force=false}) async {
   if(trafficTileBusy || !active)return;
   if(!force && lastTrafficProbe!=null &&
       DateTime.now().difference(lastTrafficProbe!).inMinutes<4)return;
   trafficTileBusy=true;
   lastTrafficProbe=DateTime.now();
   try {
     final uri=Uri.parse('$api/traffic/status').replace(queryParameters:{
       'lat':'${p.latitude}','lon':'${p.longitude}'
     });
     final response=await http.get(uri).timeout(
       const Duration(seconds:20));
     if(response.statusCode!=200){
       throw Exception('HTTP ${response.statusCode}');
     }
     final result=Map<String,dynamic>.from(jsonDecode(response.body) as Map);
     if(mounted && active){
       setState((){
         trafficTileStatus='${result['status'] ?? 'unavailable'}';
         trafficTileMessage='${result['message'] ?? 'Trafic indisponible'}';
         trafficCheckedAt=DateTime.tryParse(
           '${result['checked_at']}')?.toLocal();
         if(trafficTileStatus=='live'){
           trafficTileEpoch=DateTime.now().millisecondsSinceEpoch~/90000;
         }
       });
     }
   } catch(_){
     if(mounted && active)setState((){
       trafficTileStatus='unavailable';
       trafficTileMessage='Couche trafic inaccessible : réessayer ultérieurement';
       trafficCheckedAt=null;
     });
   }finally{
     trafficTileBusy=false;
   }
 }
 Future<void> loadMarket(Position p) async {
''')

replace("   if(marketBusy||!active)return;",
        "   if(marketBusy||!active)return;\n   loadTrafficMap(p);")

replace("           if(pos!=null)CircleLayer(circles:[",'''
           // Transparent official TomTom traffic tiles; never draw simulated
           // road colors when the upstream source is unavailable.
           if(wantsTraffic && trafficTileStatus=='live')
             TileLayer(
               urlTemplate:
                 '$api/traffic/tiles/{z}/{x}/{y}.png?v=$trafficTileEpoch',
               userAgentPackageName:'fr.taxispot.taxispot_ai',
               maxNativeZoom:18),
           if(pos!=null)CircleLayer(circles:[''')

replace("             for(final item in rows.take(65))",
        "             for(final item in rows.skip(showOpportunities?3:0).take(65))")

replace("             if(dashboardPage==1)\n               for(final ev in events.take(12))",'''
             // These are the backend's ranked taxi *stations*; their
             // scores do not mean measured demand or guaranteed clients.
             if(showOpportunities)
               for(final entry in rows.take(3).toList().asMap().entries)
                 if(entry.value['lat'] is num &&
                    entry.value['lon'] is num)
                   Marker(point:LatLng(
                     (entry.value['lat'] as num).toDouble(),
                     (entry.value['lon'] as num).toDouble()),
                     width:76,height:72,
                     child:tw.TaxiEstimatedOpportunityPin(
                       rank:entry.key+1,
                       score:entry.value['score'] is num
                         ?(entry.value['score'] as num).round():null,
                       routeVerified:entry.value['routing_status']=='live',
                       stationName:'${entry.value['name']}',
                       onTap:(){
                         setState(()=>focusedStation=entry.value);
                         expandDashboard();
                       })),
             if(dashboardPage==1)
               for(final ev in events.take(12))''')

replace("             TextSourceAttribution('Fond © OpenStreetMap France',",'''
             if(wantsTraffic && trafficTileStatus=='live')
               TextSourceAttribution('Trafic © TomTom',
                 onTap:()=>launchUrl(Uri.parse(
                   'https://www.tomtom.com/'))),
             TextSourceAttribution('Fond © OpenStreetMap France',''')

replace("       Positioned(\n         left:14,bottom:MediaQuery.sizeOf(context).height*.315,\n         child:mp.TaxiMapLegend(light:lightUi)),",'''
       Positioned(
         left:14,bottom:MediaQuery.sizeOf(context).height*.315+85,
         child:tw.TaxiTrafficStatus(
           status:trafficTileStatus,
           checkedAt:trafficCheckedAt,
           requested:wantsTraffic,
           light:lightUi)),
       Positioned(
         left:14,bottom:MediaQuery.sizeOf(context).height*.315,
         child:mp.TaxiMapLegend(light:lightUi)),''')

replace("           smallAction(Icons.add_rounded,'Zoom avant',",'''
           smallAction(Icons.traffic_rounded,
             wantsTraffic?'Masquer le trafic TomTom':'Afficher le trafic TomTom',
             (){
               setState(()=>wantsTraffic=!wantsTraffic);
               if(wantsTraffic && pos!=null)loadTrafficMap(pos!,force:true);
             }),
           const SizedBox(height:8),
           smallAction(Icons.auto_graph_rounded,
             showOpportunities?'Masquer les scores estimés':
               'Afficher les pistes estimées',
             ()=>setState(()=>showOpportunities=!showOpportunities)),
           const SizedBox(height:8),
           smallAction(Icons.add_rounded,'Zoom avant',''')

replace("               if(dashboardPage==0) ...[",'''
               if(dashboardPage==0) ...[
                 Padding(padding:const EdgeInsets.only(top:8,bottom:2),
                   child:Text(
                     'Repères 1 à 3 = pistes estimées, fiabilité faible. '
                     'Scores heuristiques, aucun comptage de clients.',
                     style:TextStyle(color:muted,fontSize:12))),
''')

replace("                 sectionTitle('Fiabilité des sources',Icons.fact_check_outlined),",'''
                 sectionTitle('Fiabilité des sources',Icons.fact_check_outlined),
                 subsection('Trafic sur la carte · TomTom',
                   trafficTileStatus,
                   '$trafficTileMessage. Affiché uniquement si la source répond.'
                   ' Rafraîchissement contrôlé, selon la disponibilité du fournisseur.'),''')

ui.write_text(s,encoding="utf-8")
print("V2.2 traffic and estimates overlay applied")
