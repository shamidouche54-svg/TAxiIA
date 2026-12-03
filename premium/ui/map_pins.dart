import 'package:flutter/material.dart';

/// Quiet taxi-specific markers; no crowd, traffic or availability is inferred.
class TaxiMapPin extends StatelessWidget {
  final IconData icon;
  final bool highlighted;
  final Color background;
  final String semanticsLabel;
  final VoidCallback onTap;
  final bool showPointer;

  const TaxiMapPin({
    super.key,
    required this.icon,
    required this.background,
    required this.semanticsLabel,
    required this.onTap,
    this.highlighted=false,
    this.showPointer=true,
  });

  @override
  Widget build(BuildContext context) {
    final foreground=highlighted?const Color(0xFF0B191B):Colors.white;
    return Semantics(
      button:true,
      label:semanticsLabel,
      child:GestureDetector(
        onTap:onTap,
        child:Center(
          child:Column(mainAxisSize:MainAxisSize.min,children:[
            Container(
              width:highlighted?42:36,
              height:highlighted?42:36,
              decoration:BoxDecoration(
                color:background,
                borderRadius:BorderRadius.circular(highlighted?14:12),
                border:Border.all(color:Colors.white,width:2),
                boxShadow:[BoxShadow(
                  color:Colors.black.withValues(alpha:.26),
                  blurRadius:9,offset:const Offset(0,3))],
              ),
              child:Icon(icon,color:foreground,size:highlighted?22:19),
            ),
            if(showPointer)CustomPaint(
              size:const Size(12,7),painter:_PinTipPainter(background)),
          ]),
        ),
      ),
    );
  }
}

class _PinTipPainter extends CustomPainter {
  final Color color;
  const _PinTipPainter(this.color);
  @override
  void paint(Canvas canvas,Size size) {
    final path=Path()
      ..moveTo(0,0)..lineTo(size.width,0)
      ..lineTo(size.width/2,size.height)..close();
    canvas.drawPath(path,Paint()..color=color);
  }
  @override bool shouldRepaint(_PinTipPainter old)=>old.color!=color;
}

class TaxiMapLegend extends StatelessWidget {
  final bool light;
  const TaxiMapLegend({super.key,required this.light});
  @override
  Widget build(BuildContext context) {
    final ink=light?const Color(0xFF16272D):Colors.white;
    final surface=light?Colors.white:const Color(0xFF14242C);
    return Container(
      padding:const EdgeInsets.symmetric(horizontal:10,vertical:9),
      decoration:BoxDecoration(
        color:surface.withValues(alpha:.97),
        borderRadius:BorderRadius.circular(13),
        boxShadow:[BoxShadow(color:Colors.black.withValues(alpha:.12),blurRadius:10)]),
      child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
        _entry(const Color(0xFF16877A),'Stations de taxi',ink),
        const SizedBox(height:6),
        _entry(const Color(0xFFBC7950),'Événements publiés',ink),
      ]),
    );
  }

  Widget _entry(Color color,String label,Color ink)=>Row(
    mainAxisSize:MainAxisSize.min,children:[
      Container(width:11,height:11,decoration:BoxDecoration(
        color:color,borderRadius:BorderRadius.circular(4))),
      const SizedBox(width:7),
      Text(label,style:TextStyle(color:ink,fontWeight:FontWeight.w600,fontSize:11)),
    ]);
}
