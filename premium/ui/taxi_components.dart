import 'package:flutter/material.dart';

/// TaxiSpot UI tokens, independent of data availability and API clients.
class TaxiColors {
  static const deep = Color(0xFF0B151B);
  static const surface = Color(0xFF14242C);
  static const surfaceRaised = Color(0xFF1D313A);
  static const jade = Color(0xFF43D6B0);
  static const ink = Color(0xFF14212B);
  static const paper = Color(0xFFF7F9FA);
  static const mutedDark = Color(0xFFB2C7CC);
  static const mutedLight = Color(0xFF51616C);
  static const amber = Color(0xFFFFC56D);

  static Color background(bool light) => light ? paper : deep;
  static Color panel(bool light) => light ? Colors.white : surface;
  static Color raised(bool light) => light ? const Color(0xFFEBF2F1) : surfaceRaised;
  static Color foreground(bool light) => light ? ink : Colors.white;
  static Color muted(bool light) => light ? mutedLight : mutedDark;
  static Color accent(bool light) => light ? const Color(0xFF087F71) : jade;
}

class TaxiPanel extends StatelessWidget {
  final Widget child;
  final bool light;
  final EdgeInsetsGeometry padding;
  const TaxiPanel({super.key, required this.child, required this.light,
      this.padding = const EdgeInsets.all(14)});
  @override Widget build(BuildContext context) => Container(
    padding: padding,
    decoration: BoxDecoration(
      color: TaxiColors.raised(light), borderRadius: BorderRadius.circular(20)),
    child: child,
  );
}

class TaxiLabel extends StatelessWidget {
  final String label;
  final bool light;
  final IconData? icon;
  const TaxiLabel({super.key,required this.label,required this.light,this.icon});
  @override Widget build(BuildContext context) => Row(children:[
    if(icon!=null) ...[
      Icon(icon,size:17,color:TaxiColors.accent(light)),
      const SizedBox(width:8),
    ],
    Expanded(child:Text(label,style:TextStyle(
      fontWeight:FontWeight.w800,fontSize:13,
      color:TaxiColors.foreground(light))))
  ]);
}

class TaxiStatus extends StatelessWidget {
  final String status;
  final bool light;
  const TaxiStatus({super.key,required this.status,required this.light});
  @override Widget build(BuildContext context){
    final ok=status=='live'||status=='available';
    final waiting=status=='loading';
    final color=ok?TaxiColors.accent(light):
      waiting?TaxiColors.muted(light):TaxiColors.amber;
    final label=ok?'Actualisé':status=='stale'?'Ancien':
      status=='needs_configuration'?'Non connecté':
      status=='unavailable'||status=='auth_error'?'Indisponible':
      status=='loading'?'Chargement':'Non confirmé';
    return Container(
      padding:const EdgeInsets.symmetric(horizontal:10,vertical:6),
      decoration:BoxDecoration(
        color:color.withValues(alpha:.12),borderRadius:BorderRadius.circular(30)),
      child:Row(mainAxisSize:MainAxisSize.min,children:[
        Icon(ok?Icons.check_circle_outline:
          waiting?Icons.sync:Icons.info_outline,size:14,color:color),
        const SizedBox(width:5),
        Text(label,style:TextStyle(color:color,fontSize:12,
          fontWeight:FontWeight.w700)),
      ]),
    );
  }
}

class TaxiMetric extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;
  final bool light;
  const TaxiMetric({super.key,required this.label,required this.value,
    required this.icon,required this.light});
  @override Widget build(BuildContext context)=>Row(
    mainAxisSize:MainAxisSize.min,children:[
      Icon(icon,size:16,color:TaxiColors.accent(light)),
      const SizedBox(width:5),
      Flexible(child:Text('$value $label',overflow:TextOverflow.ellipsis,
        style:TextStyle(color:TaxiColors.foreground(light),fontSize:12,
          fontWeight:FontWeight.w600))),
    ]);
}

class TaxiDestination extends StatelessWidget {
  final String title;
  final String subtitle;
  final IconData icon;
  final bool light;
  final VoidCallback onTap;
  final String? detail;
  const TaxiDestination({super.key,required this.title,required this.subtitle,
    required this.icon,required this.light,required this.onTap,this.detail});
  @override Widget build(BuildContext context)=>Semantics(
    button:true,label:'Afficher $title',
    child:Material(color:Colors.transparent,
      child:InkWell(onTap:onTap,borderRadius:BorderRadius.circular(18),
        child:Container(
          constraints:const BoxConstraints(minHeight:68),
          padding:const EdgeInsets.symmetric(horizontal:13,vertical:10),
          decoration:BoxDecoration(
            borderRadius:BorderRadius.circular(18),
            color:TaxiColors.raised(light)),
          child:Row(children:[
            SizedBox(width:40,height:40,child:DecoratedBox(
              decoration:BoxDecoration(
                color:TaxiColors.accent(light).withValues(alpha:.13),
                borderRadius:BorderRadius.circular(13)),
              child:Icon(icon,color:TaxiColors.accent(light),size:21))),
            const SizedBox(width:12),
            Expanded(child:Column(crossAxisAlignment:CrossAxisAlignment.start,
              mainAxisSize:MainAxisSize.min,children:[
              Text(title,maxLines:2,overflow:TextOverflow.ellipsis,
                style:TextStyle(fontSize:14,fontWeight:FontWeight.w700,
                  color:TaxiColors.foreground(light))),
              const SizedBox(height:3),
              Text(subtitle,maxLines:2,overflow:TextOverflow.ellipsis,
                style:TextStyle(fontSize:12,color:TaxiColors.muted(light))),
              if(detail!=null)Padding(
                padding:const EdgeInsets.only(top:3),
                child:Text(detail!,style:TextStyle(fontSize:11,
                  color:TaxiColors.accent(light)))),
            ])),
            const SizedBox(width:6),
            Icon(Icons.chevron_right_rounded,color:TaxiColors.muted(light))
          ]),
        ),
      ),
    ),
  );
}

class TaxiEmpty extends StatelessWidget {
  final String text;
  final bool light;
  final IconData icon;
  const TaxiEmpty({super.key,required this.text,required this.light,
    this.icon=Icons.info_outline});
  @override Widget build(BuildContext context)=>TaxiPanel(light:light,
    child:Row(children:[
      Icon(icon,color:TaxiColors.muted(light),size:20),
      const SizedBox(width:10),
      Expanded(child:Text(text,style:TextStyle(
        color:TaxiColors.muted(light),fontSize:13))),
    ]),
  );
}
