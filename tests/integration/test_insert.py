from db import insert_article

ok = insert_article('http://example','example.com','f.txt','raw','clean',0,'saved')
print('insert_article returned ->', ok)
