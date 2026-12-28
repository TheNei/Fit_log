export default {
  server: {
    host:'127.0.0.1',
    port:5173,
    strictPort:true,
    proxy:{'/api':'http://127.0.0.1:8000'},
    fs:{deny:['**/.git/**','**/.env*','**/*.{crt,pem,sqlite,sqlite3,db}','**/data/**','**/.venv/**']}
  }
}

