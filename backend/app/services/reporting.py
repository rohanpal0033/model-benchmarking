from __future__ import annotations
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
EVENTS=("release","pitching","impact")

def _table(data,widths=None,font=7.5):
 t=Table(data,colWidths=widths,repeatRows=1);t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e7e7e7")),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),font),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#b7b7b7")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f7f7f7")]),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]));return t
def _fmt(v,pct=False):
 if v is None:return "N/A"
 if pct:return f"{float(v)*100:.1f}%"
 if isinstance(v,float):return f"{v:.2f}"
 return str(v)
def create_csv(s,output):
 rows=[]
 if s.get("report_kind")=="model_vs_model_benchmark":
  for m in s.get("models",[]):
   for k,v in m.get("ball_detection",{}).items():rows.append({"section":"Detection","model":m["model"],"metric":k,"value":v})
   for e,x in m.get("events",{}).items():
    for k,v in x.items():
     if k!="disagreements":rows.append({"section":e.title(),"model":m["model"],"metric":k,"value":v})
   rows.append({"section":"Ranking","model":m["model"],"metric":"rank","value":m.get("rank")});rows.append({"section":"Ranking","model":m["model"],"metric":"overall_score","value":m.get("overall_score")})
   for d in m.get("disagreements",[]):rows.append({"section":"Disagreement","model":m["model"],"metric":d["event"],"value":f'{d["source_id"]}: GT={d["ground_truth"]}, Pred={d["model_frame"]}, Δ={d["delta_frames"]}'})
 pd.DataFrame(rows).to_csv(output,index=False,encoding="utf-8-sig")
def create_excel(s,output):
 with pd.ExcelWriter(output,engine="openpyxl") as w:
  if s.get("report_kind")=="model_vs_model_benchmark":
   pd.DataFrame([{"Rank":m.get("rank"),"Model":m.get("model"),"Overall Score":m.get("overall_score")} for m in s.get("models",[])]).to_excel(w,sheet_name="Model Ranking",index=False)
   pd.DataFrame([{"Model":m["model"],**m.get("ball_detection",{})} for m in s.get("models",[])]).to_excel(w,sheet_name="Detection Metrics",index=False)
   ev=[];dis=[]
   for m in s.get("models",[]):
    for e,x in m.get("events",{}).items():ev.append({"Model":m["model"],"Event":e.title(),**{k:v for k,v in x.items() if k!="disagreements"}})
    for d in m.get("disagreements",[]):dis.append({"Model":m["model"],**d})
   pd.DataFrame(ev).to_excel(w,sheet_name="Event Metrics",index=False);pd.DataFrame(dis).to_excel(w,sheet_name="Frame Disagreements",index=False)
  else:
   pd.DataFrame().to_excel(w,sheet_name="Metrics",index=False)
def _mvm(s,out):
 doc=SimpleDocTemplate(str(out),pagesize=A4,rightMargin=30,leftMargin=30,topMargin=28,bottomMargin=28)
 st=getSampleStyleSheet();st.add(ParagraphStyle(name="TC",parent=st["Title"],alignment=TA_CENTER,fontSize=20));st.add(ParagraphStyle(name="Small",parent=st["BodyText"],fontSize=7.5,leading=9,textColor=colors.HexColor("#555")))
 ms=s.get("models",[]);best=s.get("best_model",{});b=s.get("benchmark",{});gt=s.get("ground_truth",{});dep=s.get("deployment",{})
 story=[Paragraph("MODEL VS MODEL — BENCHMARK REPORT",st["TC"]),Paragraph(f"{len(ms)} Models • Same Frozen Benchmark Dataset",st["Heading2"]),Spacer(1,8)]
 story += [Paragraph("1. Executive Summary",st["Heading1"]),_table([['Metric','Result'],['Best model',best.get('model','N/A')],['Overall score',_fmt(best.get('overall_score'),True)],['Models evaluated',len(ms)],['Clips evaluated',b.get('evaluated_clips','N/A')],['Ground Truth',gt.get('status','N/A')],['Ground Truth coverage',_fmt(gt.get('coverage'),True)],['Prediction API',dep.get('prediction_api_status','N/A')]],[160,350]),Spacer(1,12)]
 rank=[['Rank','Model','Overall','Precision','Recall','F1']]
 for m in ms:
  bd=m.get('ball_detection',{})
  rank.append([m.get('rank'),m.get('model'),_fmt(m.get('overall_score'),True),_fmt(bd.get('precision'),True),_fmt(bd.get('recall'),True),_fmt(bd.get('f1'),True)])
 story += [Paragraph("2. Model Ranking",st["Heading1"]),_table(rank,[45,185,75,75,70,65],7),Paragraph("Rank is based on performance against the same Ground Truth. Checkpoint size and parameter count are supplementary and do not determine the winner.",st["Small"]),PageBreak()]
 det=[['Model','Precision','Recall','F1','Mean center error (px)']]
 for m in ms:
  bd=m.get('ball_detection',{})
  det.append([m.get('model','N/A'),_fmt(bd.get('precision'),True),_fmt(bd.get('recall'),True),_fmt(bd.get('f1'),True),_fmt(bd.get('mean_center_error_px'))])
 story += [Paragraph("3. Detection Performance",st["Heading1"]),_table(det,[150,85,85,80,110],7),Spacer(1,10),Paragraph("4. Event & Temporal Performance",st["Heading1"])]
 ev=[['Model','Event','Exact','≤1f','≤2f','≤5f','Mean Δ','Median Δ','Missing']]
 for m in ms:
  for e in EVENTS:
   x=m.get('events',{}).get(e,{})
   ev.append([m.get('model','N/A'),e.title(),_fmt(x.get('exact_frame_agreement'),1),_fmt(x.get('within_1_frame'),1),_fmt(x.get('within_2_frames'),1),_fmt(x.get('within_5_frames'),1),_fmt(x.get('mean_frame_difference')),_fmt(x.get('median_frame_difference')),_fmt(x.get('missing_events'))])
 story += [_table(ev,[70,55,47,42,42,42,50,50,48],5.9),PageBreak()]
 story += [Paragraph("5. Detailed Frame Disagreements",st["Heading1"]),Paragraph("Every non-exact Release, Pitching or Impact result is listed with its Ground Truth frame and model frame. Missing predictions are explicit.",st["Small"]),Spacer(1,5)]
 dis=[['Model','Source','Event','GT','Pred','Δ','Status']]
 for m in ms:
  for d in m.get('disagreements',[]):
   if d.get('status')!='exact':dis.append([m.get('model','N/A'),d.get('source_id','—'),str(d.get('event','')).title(),d.get('ground_truth','—'),d.get('model_frame','—'),d.get('delta_frames','—'),d.get('status','—')])
 if len(dis)==1:dis.append(['—','—','—','—','—','—','No disagreements'])
 story += [_table(dis,[70,48,58,55,55,42,90],6.2),Spacer(1,12),Paragraph("6. Ground Truth & Benchmark Setup",st["Heading1"]),_table([['Item','Value'],['Source',b.get('ground_truth_source','N/A')],['Coverage',_fmt(gt.get('coverage'),True)],['Evaluated clips',b.get('evaluated_clips','N/A')],['Total clips in package',b.get('total_clips','N/A')],['Point tolerance',f"{b.get('point_tolerance_px','N/A')} px"],['Events',', '.join(e.title() for e in b.get('events',[]))]],[160,350]),PageBreak()]
 cfg=[['Model','Total parameters','Trainable','Non-trainable','Tensor count','Size (MB)','Epoch','Framework','Architecture']]
 for m in ms:
  c=m.get('checkpoint_metadata',{})
  cfg.append([m.get('model','N/A'),c.get('total_parameters','N/A'),c.get('trainable_parameters','N/A'),c.get('non_trainable_parameters','N/A'),c.get('tensor_count','N/A'),c.get('checkpoint_size_mb','N/A'),c.get('epoch','N/A'),c.get('framework','N/A'),c.get('architecture','N/A')])
 story += [Paragraph("7. Model Configuration",st["Heading1"]),_table(cfg,[70,65,55,65,55,55,40,55,70],5.2),Spacer(1,12),Paragraph("8. Selection & Deployment",st["Heading1"]),_table([['Step','Result'],['Selected model',best.get('model','N/A')],['Model Registry',dep.get('registry_status','N/A')],['Prediction API',dep.get('prediction_api_status','N/A')]], [160,350]),Spacer(1,12),Paragraph("Metric interpretation",st["Heading2"]),Paragraph("Precision, Recall and F1 describe ball detection when the Ground Truth provides compatible detections. Exact-frame and tolerance metrics describe Release, Pitching and Impact timing. N/A means the supplied Ground Truth or model JSON does not contain the data required for that metric.",st["BodyText"])]
 doc.build(story)
def create_pdf(s,out):
 if s.get("report_kind")=="model_vs_model_benchmark":return _mvm(s,out)
 doc=SimpleDocTemplate(str(out),pagesize=A4,rightMargin=36,leftMargin=36,topMargin=36,bottomMargin=36);st=getSampleStyleSheet();story=[Paragraph("MODEL BENCHMARKING REPORT",st["Title"])]
 for scope,data in s.items():
  if isinstance(data,dict):
   rows=[["Metric","Value"]]+[[str(k).replace("_"," "),str(v)] for k,v in data.items() if not isinstance(v,(dict,list))]
   if len(rows)>1:story += [Paragraph(str(scope).replace("_"," ").title(),st["Heading2"]),_table(rows,[230,230]),Spacer(1,12)]
 doc.build(story)
