
import 'package:flutter/material.dart';

/// Ranked estimates on map. NOT taxi demand observations or heat-map samples.
class TaxiEstimatedOpportunityPin extends StatelessWidget {
  final int rank;
  final int? score;
  final bool routeVerified;
  final VoidCallback onTap;
  final String stationName;

  const TaxiEstimatedOpportunityPin({
    super.key,
    required this.rank,
    required this.score,
    required this.routeVerified,
    required this.stationName,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) => Semantics(
    button:true,
    label:'Piste estimée numéro $rank, $stationName, '
      'score hypothétique ${score ?? 'indisponible'} sur 100',
    child:GestureDetector(
      onTap:onTap,
      child:Center(child:Column(mainAxisSize:MainAxisSize.min,children:[
        Container(
          width:68,
          constraints:const BoxConstraints(minHeight:43),
          padding:const EdgeInsets.fromLTRB(5,5,5,4),
          decoration:BoxDecoration(
            color:const Color(0xFF142B33),
            border:Border.all(color:const Color(0xFF43D6B0),width:2),
            borderRadius:BorderRadius.circular(12),
            boxShadow:[BoxShadow(color:Colors.black.withValues(alpha:.28),
              offset:const Offset(0,3),blurRadius:9)],
          ),
          child:Column(mainAxisSize:MainAxisSize.min,children:[
            Row(mainAxisAlignment:MainAxisAlignment.center,children:[
              Text('$rank',style:const TextStyle(
                fontWeight:FontWeight.w900,fontSize:18,
                color:Color(0xFF43D6B0))),
              const SizedBox(width:4),
              const Text('EST.',style:TextStyle(
                fontSize:10,fontWeight:FontWeight.w900,color:Colors.white)),
            ]),
            Text(score==null?'Score N/D':'Score $score/100',
              style:const TextStyle(color:Colors.white,fontSize:9,
                fontWeight:FontWeight.w600)),
          ]),
        ),
        CustomPaint(size:const Size(12,7),painter:_Triangle()),
      ])),
    ),
  );
}

class _Triangle extends CustomPainter {
  @override
  void paint(Canvas canvas,Size s){
    canvas.drawPath(Path()
      ..moveTo(0,0)..lineTo(s.width,0)
      ..lineTo(s.width/2,s.height)..close(),
      Paint()..color=const Color(0xFF43D6B0));
  }
  @override bool shouldRepaint(_Triangle old)=>false;
}

class TaxiTrafficStatus extends StatelessWidget {
  final String status;
  final DateTime? checkedAt;
  final bool requested;
  final bool light;
  const TaxiTrafficStatus({
    super.key,required this.status,required this.checkedAt,
    required this.requested,required this.light});

  @override Widget build(BuildContext context){
    final available=status=='live';
    final label=!requested?'Trafic masqué':
      status=='loading'?'Trafic : vérification':
      available?'Trafic TomTom':
      status=='needs_configuration'?'Trafic non connecté':
      status=='auth_error'?'Accès TomTom refusé':
      status=='rate_limited'?'Quota trafic atteint':
      'Trafic indisponible';
    final fg=light?const Color(0xFF17272D):Colors.white;
    final bg=light?Colors.white:const Color(0xFF14242C);
    final detail=(available && requested && checkedAt!=null)
      ?'Vérifié ${checkedAt!.hour.toString().padLeft(2,'0')}:'
        '${checkedAt!.minute.toString().padLeft(2,'0')}'
      :'';
    return Container(
      padding:const EdgeInsets.symmetric(horizontal:10,vertical:9),
      decoration:BoxDecoration(color:bg.withValues(alpha:.96),
        borderRadius:BorderRadius.circular(13),
        boxShadow:[BoxShadow(color:Colors.black.withValues(alpha:.13),
          blurRadius:9)]),
      child:Row(mainAxisSize:MainAxisSize.min,children:[
        Icon(available && requested?Icons.traffic:Icons.info_outline,
          color:available && requested?const Color(0xFF43D6B0):
            const Color(0xFFFFC56D),size:17),
        const SizedBox(width:7),
        Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
          Text(label,style:TextStyle(color:fg,fontWeight:FontWeight.w700,
            fontSize:11)),
          if(detail.isNotEmpty)Text(detail,
            style:TextStyle(color:fg.withValues(alpha:.75),fontSize:10)),
        ]),
      ]),
    );
  }
}
