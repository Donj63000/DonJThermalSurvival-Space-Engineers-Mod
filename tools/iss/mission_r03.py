"""Hypothèses explicites, bornes de mission et cases de validation de la R03."""
import math

def budget(ship):
    mass=75000
    crew=4
    duration=24
    # Charge non propulsive. Je ne crédite aucune production solaire ni production de gaz.
    load={'Veille, radio, éclairage, commandes':65, 'Trois bouches en fonctionnement':30,
          'Kit de survie au repos':15, 'Deux gyroscopes':4,'Réservoirs':4}
    extra={'Deux générateurs pendant 2 h':.4,'Kit actif pendant 1 h, supplément':.185,
           'Deux propulseurs ioniques pendant 15 min':.1,'Portes, alertes et manœuvres':.25}
    kwh=sum(load.values())*duration+1000*sum(extra.values())
    oxygen=crew*.063*3600*duration
    # Un plein de cabine et de sas, avant soustraction du mobilier, puis 20 cycles de sas.
    pressure=(12*9*6+5*5*4)*.125
    cycles=20*5*5*4*.125
    rations=240
    # Je majore la gravité sur tout le temps de descente. Le budget des changements
    # de vitesse est la somme des efforts de translation hors compensation du poids.
    speed=90
    g=9.81
    dt=720
    efficiency=min(98400*.001556/.125,480000*.001556/.6)
    thrust=4*480000
    allowance=650
    assert efficiency>=1220
    fuel=math.ceil(1.15*mass*(dt*g+allowance)/1220)
    return dict(masse_max_kg=mass,marge_kg=round(mass-ship['masse_nue'],1),
                masse_vide_kg=ship['masse_nue'], passagers=crew, duree_h=duration,
                O2_respiration_L=round(oxygen,2), O2_premier_plein_L=pressure,
                O2_sas_L=cycles, O2_budget_L=math.ceil(1.25*(oxygen+pressure+cycles)),
                O2_L=100000, O2_depart_L=90000, H2_L=1000000, H2_depart_L=900000,
                H2_budget_L=fuel, H2_marge_L=900000-fuel, rendement_Ns_L=1220,
                batterie_kWh=6000, batterie_depart_kWh=5400, consommation_kWh=round(kwh),
                continu_kW=load, pointes_MWh=extra, vivres=rations,
                demande_alimentaire_max=crew*duration/.75, ration_utilisable=.6,
                masse_vivres_kg=rations*1.5, volume_vivres_L=rations*1.25,
                glace_kg=1000, parachutes=10,toiles_rechange=10,
                poussee_N=thrust,ratio_poids=round(thrust/(mass*g),3),
                ratio_degrade=round(.75*thrust/(mass*g),3),
                freinage_90m_s_m=round(speed**2/(2*(.75*thrust/mass-g)),1),
                distance_km=500, entree_gravite_km=45, vitesse_m_s=speed, vitesse_entree_m_s=80,
                temps_gravite_s=dt, delta_v_m_s=allowance, duree_reference_min=round((455000/speed+dt+300)/60,1))

CHECKS = [
    ('À quai','Plein et charge','CS01 à CS03','Station alimentée, propulseurs coupés. Charger par lots. Mettre les réservoirs des capsules en stockage pendant la recharge. Vérifier les stocks localement.'),
    ('Départ','État de vol','Chaque capsule','Quatre places au plus. Masse réelle ≤ 75 t. H₂, O₂ et batteries ≥ 90 %. Vérifier 10 toiles en trappes, bouteilles, vivres, GPS et dégagement du trajet.'),
    ('Départ','Embarquement','H01 à H03','Portail fermé, baie en pression. Franchir les deux portes de la station. Garder le casque fermé durant la transition de grille. Cycler le sas propre à la capsule sans ouvrir ses deux portes ensemble.'),
    ('Départ','Isolement','Hangar','Confirmer les deux portes SG et les deux portes LG fermées. Couper la commande des accès fermés. Vérifier 100 % dans la cabine, autonomie et places occupées avant de vider le hangar.'),
    ('Départ','Récupération','Hangar','Garder au moins 3 000 L disponibles dans les réservoirs O₂ de la station. Vider la baie. Si le niveau ne descend pas ou si une confirmation manque, garder le portail fermé et reprendre le cycle.'),
    ('Départ','Ouverture','Hangar','À 0 % confirmé, ouvrir les 10 éléments du portail. Vérifier ouverture complète, seuil vide et vue extérieure. Ne jamais autoriser le départ sur minuterie seule.'),
    ('Départ','Séparation','Pilote','Batteries Auto, gaz en distribution, amortisseurs coupés, poussée nulle. Libérer uniquement le connecteur de cette capsule et désactiver son attraction. Vérifier la séparation.'),
    ('Départ','Translation','Pilote','Allumer uniquement les deux propulseurs ioniques de sortie. Avancer dans l’axe à 1 m/s maximum au portail. Une fois la poupe sortie, aller à 5 m/s maximum sans tourner.'),
    ('Départ','Dégagement','Pilote','Attendre que la poupe soit à 170 m du portail. Confirmer le couloir libre, puis activer le H₂ et les amortisseurs avant de pivoter. Un seul départ à la fois.'),
    ('Navigation','Route','Pilote','Choisir une destination habitable vérifiée. Suivre les GPS préparés. Contrôler obstacles et distance restante. En espace dégagé, croisière inertielle à 90 m/s, corrections manuelles.'),
    ('Retour','Entrée','Pilote','Revenir en freinage avant la gravité, train vers le sol. Limiter la vitesse à 80 m/s à l’entrée. Compter la totalité du temps sous gravité.'),
    ('Retour','Approche','Pilote','À 3 000 m contrôler le relief et réduire sous 40 m/s avant 1 500 m. Vérifier les parachutes armés. Conserver la portance motorisée. À 200 m viser moins de 8 m/s, au contact moins de 2 m/s.'),
    ('Retour','Installation','Équipage','Immobiliser et contrôler les patins, couper les propulseurs. Garder un évent actif. Confirmer l’air respirable, la température et les réserves avant de sortir par le sas.'),
]
ALERTS = [
    ('H₂','Gas Tank Filled %','≤ 35 %','Alerte carburant, renoncer aux détours et recalculer la marge.'),
    ('O₂','Gas Tank Filled %','≤ 40 %','Contrôler les fuites et la glace avant de lancer un générateur.'),
    ('Batteries','Stored Power %','≤ 30 %','Délester et préserver ventilation et pilotage.'),
    ('Altitude','Altitude','≤ 3 000 m','Alerte sonore et lumineuse, contrôle des patins et du freinage.'),
    ('Portes','Door Opened','Une porte ouverte','Signaler le sas en cycle. Confirmer les deux fermetures avant de partir.'),
    ('Connecteur','Connector Connected','Verrouillé','Inhiber les propulseurs au quai. Aucun allumage automatique au déverrouillage.'),
    ('Parachutes','Auto deploy','1 000 m','Dix trappes préchargées, réglage identique. Déclenchement manuel de secours.'),
]
