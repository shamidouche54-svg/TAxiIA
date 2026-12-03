
"""Apply after V1.3. Uses same Render build command and does not expose API keys."""
from pathlib import Path
import shutil
root = Path(__file__).resolve().parents[1] / 'taxispot_ai'
backend = root / 'backend/main.py'
mobile = root / 'mobile/lib/main.dart'
shutil.copyfile(Path(__file__).with_name('routing.py'),backend.parent/'routing.py')

s=backend.read_text(encoding='utf-8')
s+='''
from routing import ranked_routes

@app.get('/route-recommendations')
async def route_recommendations(
    lat:float=Query(ge=-90,le=90),
    lon:float=Query(ge=-180,le=180),
    radius:float=Query(5,ge=0.1,le=30)
):
    official=await stations()
    ranked=rank(official,lat,lon,radius,
        datetime.now(ZoneInfo('Europe/Paris')).hour)
    outcome=await ranked_routes(ranked,lat,lon)
    return {
        **outcome, 'source':'Ville de Paris / TomTom Routing',
        'stale':time.time()-fetched >= 3600,
        'fetched_at':datetime.fromtimestamp(fetched,timezone.utc).isoformat(),
        'model':'temps routier TomTom actuel + recettes et attentes hypothétiques',
        'radius_km':radius,
    }
'''
s=s.replace("version='1.3.0'","version='1.4.0'")
backend.write_text(s,encoding='utf-8')

s=mobile.read_text(encoding='utf-8')
if "final uri=Uri.parse('$api/recommendations')" not in s:
    raise RuntimeError('V1.4: missing station search endpoint anchor')
s=s.replace("final uri=Uri.parse('$api/recommendations')",
    "final uri=Uri.parse('$api/route-recommendations')",1)
s=s.replace("DateTime.now().difference(lastAlert).inMinutes>=10",
    "DateTime.now().difference(lastAlert).inMinutes>=15",1)
old="if(alerts&&!stale&&previous!=null&&previous!=top['id']&&baseline>0&&ca>=baseline*1.2&&DateTime.now().difference(lastAlert).inMinutes>=15)"
new="if(alerts&&!stale&&top['routing_status']=='live'&&previous!=null&&previous!=top['id']&&baseline>0&&ca>=baseline*1.2&&ca-baseline>=8&&DateTime.now().difference(lastAlert).inMinutes>=15)"
if old not in s:raise RuntimeError('V1.4: missing alert anchor')
s=s.replace(old,new,1)
s=s.replace("'Nouvelle piste estimée', '${top['name']} : ${top['ca_hour']} €/h hypothétiques. À vérifier à l’arrêt.'",
    "'Nouvelle opportunité de trajet', '${top['name']} : trajet TomTom ${top['route_duration_min']} min, potentiel estimé ${top['ca_hour']} €/h. Vérifier à l’arrêt.'",1)
if "           Text('Potentiel simulé : ${item['ca_hour']} €/h'," not in s:
    raise RuntimeError('V1.4: missing UI ranking anchor')
s=s.replace("           Text('Potentiel simulé : ${item['ca_hour']} €/h',", """
         if(item['routing_status']=='live') ...[
           const SizedBox(height:8),
           Row(children:[
             const Icon(Icons.route_outlined,size:17,color:mint),
             const SizedBox(width:7),
             Expanded(child:Text(
               'Trajet réel : ${item['route_duration_min']} min · '
               '${item['road_distance_km']} km',
               style:const TextStyle(color:mint,fontWeight:FontWeight.w700))),
           ]),
           const SizedBox(height:4),
           Text('Trafic : +${item['traffic_delay_min']} min · '
             '${item['traffic_level']=='heavy'?'Fort':item['traffic_level']=='moderate'?'Modéré':'Fluide'}',
             style:TextStyle(
               color:item['traffic_level']=='heavy'?Colors.orangeAccent:soft,
               fontSize:12)),
         ] else
           const Padding(padding:EdgeInsets.only(top:6),
             child:Text('Itinéraire TomTom indisponible : classement indicatif',
               style:TextStyle(color:Colors.orangeAccent,fontSize:11))),
           Text('Potentiel simulé : ${item['ca_hour']} €/h',""",1)
s=s.replace("Aucune file ni circulation en direct. ",
   "Trafic TomTom selon disponibilité; aucune file mesurée. ",1)
mobile.write_text(s,encoding='utf-8')
print('Applied V1.4 route-aware ranking')
