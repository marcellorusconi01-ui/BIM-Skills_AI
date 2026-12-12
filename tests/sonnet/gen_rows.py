import sys,json
sys.dont_write_bytecode=True
sys.path.insert(0,sys.argv[1]+'/skills/bim-core/scripts'); from lotto import expand
f=dict(x=[1000,6000],y=[1000,5000],base=0,top=3000,slab=200,pad=1200,thick=500,sections=[300,300,300,500])
rows=expand(dict(unit='mm',frame=f,walls=[["W",1150,2900,0,5850,3100,2500]],openings=[["D","door","W",2000,0,900,2100]],terrain=[]),'revit')
rows2=[r for r in expand(dict(unit='mm',frame=dict(f,base=3000,top=6000),walls=[],openings=[],terrain=[]),'revit') if r['kind']!='footing']
al=expand(dict(unit='mm',frame=dict(x=[1000,6000],y=[1000,5000],base=0,top=3000,slab=200,side=300,depth=500),walls=[],openings=[],terrain=[]),'allplan')
json.dump(dict(rows=rows,rows2=rows2,al=al),open(sys.argv[2],'w'))
