<?php
// nest_cli.php -- runs the calculation engine of NEST 5.2 (INPRO/IAEA) without the graphical interface.
// It uses NEST's own NestCalculation.class.php from the NEST installation; no part of the calculation is rewritten here.
//
// Usage: php nest_cli.php <NEST project folder> <cases folder> <case> <action> [input.json]
//   action = warnings | luec | fom | sd | lufc | analysis
//   (analysis reads from the json: rDetails, aVars, nciVars, nbfVars -- the same format as the Analysis page)
error_reporting(E_ERROR | E_PARSE);
$project = rtrim($argv[1], '/\\');
$storage = rtrim($argv[2], '/\\') . '/';
define('ROOT_DIR', $project);
define('STORAGE', $storage);
define('STORAGE_FOLDER', $storage);
define('CLASSES', $project . '/Api/Classes/');
define('CONFIG_FILES', $project . '/App/ConfigFiles/');
require_once CLASSES . 'NestCalculation.class.php';

$case = $argv[3];
$action = $argv[4] ?? 'luec';
$n = new NestCalculation($case);
// Desktop NEST runs on PHP 7.4, which treats empty or non-numeric text as 0 in arithmetic.
// PHP 8 rejects such arithmetic; here that text is set to 0, which reproduces PHP 7.4.
$basic = $n->basic;
foreach ($basic as $i => $row) {
    foreach ($n->rDetails as $name => $type) {
        $v = $row[$name] ?? 0;
        if (!is_numeric($v)) { $basic[$i][$name] = 0; }
    }
}
$n->basic = $basic;

switch ($action) {
    case 'warnings':
        $out = $n->validateInputs();
        break;
    case 'luec':
        $out = $n->getLUECTotal($n->rDetails, $n->getBasicVars(), $n->getNCIVars(), $n->getNBFVars(), true);
        break;
    case 'fom':
        $luec = $n->getLUECTotal($n->rDetails, $n->getBasicVars(), $n->getNCIVars(), $n->getNBFVars(), false);
        $irr = $n->getIRRTotal($n->rDetails, $n->getBasicVars(), $n->getNCIVars(), $n->getNBFVars());
        $out = array_merge_recursive($luec, $irr);
        break;
    case 'sd':
        $out = $n->getSensitivityDiagram($n->getBasicVars(), $n->getNCIVars(), $n->getNBFVars());
        break;
    case 'lufc':
        $out = $n->getLUFCTotal($n->rDetails, $n->getBasicVars(), $n->getNCIVars(), $n->getNBFVars());
        break;
    case 'analysis':
        $data = json_decode(file_get_contents($argv[5]), true);
        $out = $n->getLUECAnalysis($data['rDetails'], $data['aVars'], $data['nciVars'], $data['nbfVars']);
        break;
}
echo json_encode($out);
