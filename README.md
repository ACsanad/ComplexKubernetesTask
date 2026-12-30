# Komplex kubernetes feladat

**Albitz Csanád**
**eobpmf**
**acsanadar/python-homework**
**Backend : 19984**
**frontend port: 31631**



## 1. Áttekintő

Egy kétrétegű webalkalmazás, amit egy közös, többgépes Kubernetes clusteren (1 master + 4 worker node) futtatok a saját `eobpmf` namespace-emben.

| Komponens | Típus | Replikák | Feladata |
|---|---|---|---|
| **nginx-frontend** | Deployment + NodePort Service | 1 | Kiszolgálja a HTML oldalt, és reverse proxyként továbbítja az `/api/...` és `/health` kéréseket a backendnek |
| **python-backend** | Deployment + ClusterIP Service + HPA | 2–5 | Flask API: `/api/message`, `/api/info`, `/api/compute`, `/health` |
| **python-load-generator** | Deployment | 1 | Ugyanaz a Docker image, de `APP_MODE=load-generator`: folyamatosan CPU-igényes kéréseket küld a backend Service-nek, hogy kiváltsa a skálázást |

Fontosabb értékek:

| Érték | Beállítás |
|---|---|
| Namespace | `eobpmf` |
| Backend Service portja (ClusterIP) | `19984` (a konténer portja: `5000`) |
| Nginx NodePort | `31631` |
| Image | `acsanadar/python-homework:1.0` (majd `2.0` a frissítésnél) |

A portokat úgy választottam, hogy ne ütközzenek más hallgatók portjaival: a clusteren közös, és a NodePort clusterszinten egyedi.

## 2. Architektúra

```
 Böngésző / curl
        │  http://<NODE-IP>:31631
        ▼
┌─────────────────────┐   ConfigMap: nginx-config
│  nginx-frontend     │◄─ (default.conf + index.html)
│  Deployment: 1 Pod  │
│  NodePort :31631    │
└──────────┬──────────┘
           │ http://python-backend:19984   (Service DNS név)
           ▼
┌─────────────────────┐          ┌──────────────────────────┐
│  Service            │◄─────────│ python-load-generator    │ ConfigMap:
│  python-backend     │  közvetlen│ Deployment: 1 Pod        │ load-generator-config
│  ClusterIP :19984   │  hívás   │ (APP_MODE=load-generator)│
└──────────┬──────────┘          └──────────────────────────┘
           │ terheléselosztás
   ┌───────┼────────┐
   ▼       ▼        ▼  ... legfeljebb 5
 Pod 1   Pod 2    Pod N       ◄── HPA (python-hpa): 2–5 replika, CPU cél 50%
 (APP_MODE=server)
```

**Ki kit hív:**
- A felhasználó az Nginx-et éri el kívülről a NodePorton.
- Az Nginx a `python-backend` Service DNS nevén továbbítja a kéréseket a backendnek, Pod IP nincs beégetve sehol.
- A load generator **közvetlenül a backend Service-t** hívja, az Nginx-et kikerüli. Emiatt a terhelés a backend Pod-okon jelentkezik, az Nginx szinte nem látja.

## 3. pyhthon image készítése

Az image-et a saját gépemen készítetem el, mert a jump hoston nincs Docker, a clusterben a Docker Hubról töltöttem le őket.
```bash
- docker build - t acsanadar/python - homewor k:1.0 python app 
- docker push acsa nadar/python - homework:1.0 
```


## 4. Kubernetes deployment, parancsok

```bash
kubectl create namespace eobpmf

# ConfigMapok
kubectl apply -n eobpmf -f kubernetesYamls/frontend/nginx-configmap.yaml
kubectl apply -n eobpmf -f kubernetesYamls/loadGenerator/load-generator-configmap.yaml

# Backend
kubectl apply -n eobpmf -f kubernetesYamls/backend/python-deployment.yaml
kubectl apply -n eobpmf -f kubernetesYamls/backend/python-service.yaml

# Frontend
kubectl apply -n eobpmf -f kubernetesYamls/frontend/nginx-deployment.yaml
kubectl apply -n eobpmf -f kubernetesYamls/frontend/nginx-service.yaml

# Load generator
kubectl apply -n eobpmf -f kubernetesYamls/loadGenerator/load-generator-deployment.yaml

# HPA
kubectl apply -n eobpmf -f kubernetesYamls/backend/python-hpa.yaml

kubectl get all -n eobpmf

# minden törlése
kubectl delete all, configmap -- all - n eobpmf 

```

## 5. Load generator

1. elküld a CONCURRENT_REQUESTS álétal meghatározott darab kérést egyszerre a BACKEND_URL-re,
2. megvárja, míg mind válaszol,
3. vár REQUEST_INTERVAL másodpercet,
4. logolja az eredményeket, majd újrakezdi

BACKEND_URL: A backend Service URL-je : http://python-backend:19984
REQUEST_INTERVAL:  Várakozás a batch-ek között  - 1
COMPUTE_DURATION:  Egy számítás hossza - 5
CONCURRENT_REQUESTS: Párhuzamos kérések száma batch-enként - 3 

> ** `kubectl top pods` alacsony terhelésnél (10, 1, 1)**
>
> ** `kubectl top pods` közepes terhelésnél (2, 3, 3)**
>
> ** `kubectl top pods` magas terhelésnél (1, 10, 10)**

## 6. Resource management

Mindhárom Deploymenten be van állítva a CPU és memória request és limit:

| Komponens | CPU request | CPU limit | Memória request | Memória limit |
|---|---|---|---|---|
| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx frontend | 50m | 250m | 64Mi | 128Mi |
| Load generator | 50m | 200m | 64Mi | 128Mi |

1. A CPU request, hogy mennyi erőforrás kell egy konténernek, a rendszer ennyit próbál garantálni, míg a CPU limit a felső korlát, amennyinéáél nem kaphat többet a konténer

2. Ha a konténer több erőforrást akar használni, akkor szüneteltetik a következő időablakáig, ezért lelassul

3. ha töb memóriát akar használni, a rendszer lelövi a podot és újra indítja

4. A CPU requesthez viszonyítja a klihasználtságot: Pod tényleges CPU-használata / request
5. Magas terhelésnél a legtöbb CPU-t a backend poython konténerek fogyasztják

## 7. HPA

A `python-hpa` (`autoscaling/v2`, fájl: `kubernetesYamls/backend/python-hpa.yaml`) a `python-backend` Deployment replikaszámát 2 és 5 között tartja úgy, hogy az átlagos CPU-kihasználtság a request 50%-a legyen.

| Paraméter | Érték |
|---|---|
| Célpont | Deployment `python-backend` |
| Minimum replika | 2 |
| Maximum replika | 5 |
| Metrika | CPU, átlagos kihasználtság (`Utilization`) |
| Cél | 50% |

Megfigyelés:

```bash
kubectl get hpa -n eobpmf -w
kubectl top pods -n eobpmf
kubectl describe hpa python-hpa -n eobpmf
```

### Kísérletek

- alacsony terheléssel (10, 1, 1), a backend két replikával fut.
- magas terhelésre (1, 10, 10) állítottam. A CPU-kihasználtság jóval 50% fölé ment, a HPA több replikát indított, és az 5-ös felső korlátot nem lépte túl.
- vissza az alacsony terhelésre (10, 1, 1). A HPA lefelé alapból ~5 perces stabilizációs ablakot használ, ezért kb. 5 perc múlva a replikák száma visszaállt 2-re.

## 8. Fault tolerance

### Python backend

```bash
kubectl get pods -n eobpmf
kubectl delete pod <PYTHON-POD-NEVE> -n eobpmf
kubectl get pods -n eobpmf -w
kubectl get endpoints python-backend -n eobpmf
curl http://10.254.2.85:31631/api/message
```


A törölt Pod `Terminating` állapotba kerül, és a ReplicaSet azonnal új Pod-ot indít a helyére, az új Pod néhány másodperc alatt `Running` lett. A régi Pod kb. 30 másodpercig `Terminating`.

### Nginx frontend

```bash
kubectl delete pod <NGINX-POD-NEVE> -n eobpmf
kubectl get pods -n eobpmf -w
curl http://10.254.2.85:31631/api/message
```

Az Nginx-ből egy replika fut, ezért a Pod törlése után néhány másodpercre a frontend nem elérhető, amíg az új Pod elindul. Utána a `curl` újra helyes választ ad.

## 9. Helm

A teljes alkalmazás egy Helm chartba van csomagolva (`helm/webapp`, a chart neve `eobpmfhw`). A nyers YAML-okat sablonokká alakítottam: az értékek a `values.yaml`-ban vannak.

A namespace-t a Helm hozza létre --create-namespace taggel

### Telepítés, frissítés, törlés

A `deploy.sh` ellenőrzi, hogy van-e `helm`, majd `helm upgrade --install` paranccsal telepít, ha a release még nem létezik, és frissít, ha már van.

```bash
./deploy.sh
helm uninstall webapp -n eobpmf
```

## 10. Teszt eredmények

| # | Teszt | Hogyan |
|---|---|---|---|
| 1 | Frontend elérése | `curl http://10.254.2.85:31631/` / böngésző |
| 2 | `/api/message` | `curl .../api/message` |
| 3 | `/api/info` többször, különböző hostnevek | `curl .../api/info` ismételve |
| 4 | `/api/compute` | `curl ".../api/compute?seconds=5"` | 
| 5 | Backend replikák | `kubectl get pods -n eobpmf` | 
| 6 | Erőforrás-fogyasztás | `kubectl top pods`, `kubectl top nodes` | 
| 7 | Terhelés növelése | ConfigMap módosítása + `rollout restart` | 
| 8 | HPA skálázás felfelé (max 5) | `kubectl get hpa -w` | 
| 9 | Terhelés csökkentése, vissza 2 replikára | `kubectl get hpa -w` | 
| 10 | Python Pod törlése | `kubectl delete pod` | 
| 11 | Nginx Pod törlése | `kubectl delete pod` | 
| 12 | ConfigMap módosítása | `apply` + `rollout restart` | 
| 13 | Python image frissítése (rolling update) | `image: ...:2.0` + `apply` | 
| 14 | Telepítés Helmmel | `./deploy.sh` | 
| 15 | Frissítés Helmmel | `values.yaml` módosítása + `./deploy.sh` | 
| 16 | Eltávolítás Helmmel | `helm uninstall` | 

## 12. Források és AI-használat

**Források:**
- Deployment: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Service: https://kubernetes.io/docs/concepts/services-networking/service/
- ConfigMap: https://kubernetes.io/docs/concepts/configuration/configmap/
- HPA: https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/
- HPA bemutató: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/
- Nginx konfiguráció: https://nginx.org/en/docs/beginners_guide.html

**AI-használat:** a feladat megoldása során AI asszisztens (Claude) segítségét vettem igénybe: a HTML oldal és a Python alkalmazás elkészítésénél, illetve a readme szöveges alapú diagrammjához és a markdown formázásához.